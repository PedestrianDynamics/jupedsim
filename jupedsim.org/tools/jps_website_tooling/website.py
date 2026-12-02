# SPDX-License-Identifier: LGPL-3.0-or-later
"""Assemble the complete jupedsim.org website into one output directory.

The source is the ``jupedsim.org/`` folder of the checkout, which holds the
``www/``, ``docs/`` and ``vv/`` Sphinx projects and their shared ``theme/``.
The output mirrors the Pages branch:

    <out>/                      www/ project (landing page, articles, notes)
    <out>/docs/<version>/       docs/ project
    <out>/docs/stable           symlink to the newest docs version (a
                                directory when <version> is "stable")
    <out>/docs/versions.json    version switcher data (only <version> itself
                                when it is not a release name like v2.0.0,
                                e.g. "stable" for PR previews)
    <out>/vv/<version>/         vv/ project, the V+V report (target vv only)
    <out>/vv/stable,            as for the docs
    <out>/vv/versions.json
    <out>/pagefind/             search index over www, docs/<version> and
                                vv/<version> (served as docs/stable and
                                vv/stable)

``all`` builds www and docs, not the report: the report shows the outcomes
of a V+V runner output (``python -m jupedsim.validation_verification``),
which takes hours to produce. ``vv`` builds the report alone, from the
runner output named by ``vv_results`` (passed to the project as
``JUPEDSIM_VV_RESULTS_DIR``) or, without it, as a fast build in which every
row shows "Not run"; an inherited ``JUPEDSIM_VV_RESULTS_DIR`` is ignored. A
``vv`` build into a tree that holds the www pages refreshes its index.

Build state (Sphinx doctrees, executed notebooks) is kept in ``<out>-cache``
next to it, so the output directory holds only what gets published.

Each Sphinx project is built in its own ``python -m sphinx`` process: the
``conf.py`` files mutate ``sys.path`` and carry myst-nb and autoapi
state, so they do not share an interpreter. The docs and report builds
import ``jupedsim``; run this with a ``PYTHONPATH`` that points at the build's
bindings (the CMake ``website`` targets do that through the generated
``build-website`` wrapper).
"""

from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from jps_website_tooling import pagefind, versions
from jps_website_tooling.errors import ToolError, UsageError
from jps_website_tooling.out import (
    running_in_github_action,
    write_info,
    write_warning,
)

Target = Literal["www", "docs", "vv", "all"]

VV_RESULTS_ENV = "JUPEDSIM_VV_RESULTS_DIR"
"""Environment variable naming the runner output the report shows."""

VV_NOTEBOOKS_DIR = "_notebooks"
"""Where the report puts the pages of the executed notebooks (``vv/_ext``)."""


@dataclass(frozen=True)
class BuildOptions:
    """What to build and where.

    Attributes:
        source: The ``jupedsim.org/`` folder (``www/``, ``docs/``, ``theme/``).
        out: Output directory, the local replica of the Pages tree.
        version: Docs (or report) version directory name, e.g. ``v2.0.0``
            or ``dev``; unused (may be empty) when ``target`` is ``www``.
        notebooks: Execute the docs' notebooks (``False`` sets
            ``nb_execution_mode=off``); www and the report never execute
            notebooks.
        strict: Turn Sphinx warnings into errors (``-W --keep-going``);
            the default, ``--lenient`` turns it off.
        target: What to build: the www project, the docs, the V+V report
            (``vv``), or www and docs (``all``, which also builds the
            Pagefind index).
        clean: Remove ``out`` and ``<out>-cache`` first.
        vv_results: Runner output directory (holding ``results.json``) the
            report shows; only with ``target`` ``vv``. None: a fast build.
    """

    source: Path
    out: Path
    version: str = ""
    notebooks: bool = True
    strict: bool = True
    target: Target = "all"
    clean: bool = False
    vv_results: Path | None = None


def sphinx_command(
    source: Path,
    out: Path,
    doctrees: Path,
    *,
    notebooks: bool,
    parallel: bool,
    strict: bool,
) -> list[str]:
    """Build the ``python -m sphinx`` command line for one project.

    Args:
        source: The project directory holding ``conf.py``.
        out: HTML output directory.
        doctrees: Where Sphinx keeps its doctrees (outside ``out``).
        notebooks: Execute notebooks; ``False`` adds ``nb_execution_mode=off``.
        parallel: Add ``-j auto``.
        strict: Add ``-W --keep-going`` (report every warning, then fail).

    Returns:
        The command.
    """
    cmd = [sys.executable, "-m", "sphinx", "-T"]
    if parallel:
        cmd += ["-j", "auto"]
    if strict:
        cmd += ["-W", "--keep-going"]
    cmd += ["-b", "html", "-d", str(doctrees), str(source), str(out)]
    if not notebooks:
        cmd += ["-D", "nb_execution_mode=off"]
    return cmd


def run_sphinx(
    source: Path,
    out: Path,
    doctrees: Path,
    *,
    notebooks: bool,
    parallel: bool,
    strict: bool,
    what: str,
    env: Mapping[str, str] | None = None,
) -> None:
    """Run one Sphinx build in its own process.

    Sphinx's output goes straight to this process's stdout and stderr.

    Args:
        source: The project directory holding ``conf.py``.
        out: HTML output directory.
        doctrees: Where Sphinx keeps its doctrees.
        notebooks: Execute notebooks.
        parallel: Build with ``-j auto``.
        strict: Warnings are errors.
        what: Name of the build for the error message.
        env: The environment of the Sphinx process; None inherits this
            process's environment.

    Raises:
        ToolError: If Sphinx exits non-zero.
    """
    cmd = sphinx_command(
        source,
        out,
        doctrees,
        notebooks=notebooks,
        parallel=parallel,
        strict=strict,
    )
    result = subprocess.run(cmd, env=env)
    if result.returncode != 0:
        raise ToolError(f"{what} failed with exit code {result.returncode}")


def pagefind_available() -> bool:
    """Whether the ``pagefind`` package and its binary are importable.

    Returns:
        True if both ``pagefind`` and ``pagefind_bin`` can be found.
    """
    return all(
        importlib.util.find_spec(name) is not None
        for name in ("pagefind", "pagefind_bin")
    )


def _validate(options: BuildOptions) -> tuple[Path, Path]:
    """Check the source folder and the version.

    Args:
        options: The build options.

    Returns:
        The ``www/`` and ``docs/`` project directories.

    Raises:
        UsageError: If the source is not the ``jupedsim.org`` folder, the
            version is empty while docs or the report are built, the report
            project is missing for target ``vv``, or ``vv_results`` is given
            for another target or is not a runner output.
    """
    www_dir = options.source / "www"
    docs_dir = options.source / "docs"
    if (
        not (www_dir / "conf.py").is_file()
        or not (docs_dir / "conf.py").is_file()
    ):
        raise UsageError(
            f"{options.source} is not the jupedsim.org folder "
            "(needs www/conf.py and docs/conf.py)"
        )
    if options.target == "vv" and not (options.source / "vv/conf.py").is_file():
        raise UsageError(
            f"{options.source} has no vv/conf.py (the V+V report project)"
        )
    if options.target != "www" and not options.version:
        what = "report" if options.target == "vv" else "docs"
        raise UsageError(f"the {what} version must not be empty")
    if options.vv_results is not None:
        if options.target != "vv":
            raise UsageError("--vv-results only goes with --target vv")
        if not (options.vv_results / "results.json").is_file():
            raise UsageError(
                f"{options.vv_results} has no results.json (not an output "
                "of python -m jupedsim.validation_verification)"
            )
    return www_dir, docs_dir


def _build_versioned(
    project_dir: Path,
    kind: versions.Kind,
    out: Path,
    cache: Path,
    options: BuildOptions,
    *,
    notebooks: bool,
    what: str,
    env: Mapping[str, str] | None = None,
) -> None:
    """Build a versioned project into ``<out>/<kind>/<version>`` with metadata.

    myst-nb always writes executed notebooks to ``<outdir>/../jupyter_execute``,
    i.e. into ``<out>/<kind>/``. That directory is parked in the cache between
    builds, so incremental builds still find the images the cached doctrees
    point to, and the served tree never keeps it, also when the build fails.

    Args:
        project_dir: The ``docs/`` or ``vv/`` project.
        kind: ``docs`` or ``vv``: the output subdirectory, the cache names
            and the URLs in ``versions.json``.
        out: The output root.
        cache: The ``<out>-cache`` directory.
        options: The build options.
        notebooks: Execute notebooks.
        what: Name of the build for the error message.
        env: The Sphinx process's environment; None inherits this one.
    """
    kind_out = out / kind
    target_out = kind_out / options.version
    shutil.rmtree(target_out / ".doctrees", ignore_errors=True)
    nb_out = kind_out / "jupyter_execute"
    nb_cache = cache / f"jupyter_execute-{kind}"
    if nb_cache.exists() and not nb_out.exists():
        nb_out.parent.mkdir(parents=True, exist_ok=True)
        nb_cache.rename(nb_out)
    # Only a build that needs its own environment passes one, so the call
    # for the docs stays what it was.
    extra: dict[str, Mapping[str, str]] = {} if env is None else {"env": env}
    try:
        run_sphinx(
            project_dir,
            target_out,
            cache / f"doctrees-{kind}",
            notebooks=notebooks,
            parallel=True,
            strict=options.strict,
            what=what,
            **extra,
        )
    finally:
        if nb_out.exists():
            shutil.rmtree(nb_cache, ignore_errors=True)
            nb_cache.parent.mkdir(parents=True, exist_ok=True)
            nb_out.rename(nb_cache)
    if versions.VERSION_DIR.match(options.version):
        versions.write_versions(kind_out, kind)
    else:
        # A development build (e.g. CI's "dev") lists just itself.
        versions.write_dev_versions(kind_out, options.version, kind)


def _build_docs(
    docs_dir: Path, out: Path, cache: Path, options: BuildOptions
) -> None:
    """Build the docs project into ``<out>/docs/<version>`` and its metadata.

    Args:
        docs_dir: The ``docs/`` project.
        out: The output root.
        cache: The ``<out>-cache`` directory.
        options: The build options.
    """
    _build_versioned(
        docs_dir,
        "docs",
        out,
        cache,
        options,
        notebooks=options.notebooks,
        what="docs build (docs/)",
    )


def vv_environment(vv_results: Path | None) -> dict[str, str]:
    """The environment of the report's Sphinx process.

    Args:
        vv_results: The runner output to show, or None for a fast build.

    Returns:
        This process's environment with ``JUPEDSIM_VV_RESULTS_DIR`` set to
        the absolute ``vv_results``, or removed without it.
    """
    env = dict(os.environ)
    env.pop(VV_RESULTS_ENV, None)
    if vv_results is not None:
        env[VV_RESULTS_ENV] = str(vv_results.resolve())
    return env


def _build_vv(
    vv_dir: Path, out: Path, cache: Path, options: BuildOptions
) -> None:
    """Build the V+V report into ``<out>/vv/<version>`` and its metadata.

    The runner executed the notebooks; the report only renders them.
    The pages of the executed notebooks (``_notebooks/``) are removed
    first: Sphinx never deletes the pages of documents that left the
    project, so a fast build after one with results would otherwise keep
    (and index) them. An inherited ``JUPEDSIM_VV_RESULTS_DIR`` is ignored
    (only ``--vv-results`` sets it), which a fast build says.

    Args:
        vv_dir: The ``vv/`` project.
        out: The output root.
        cache: The ``<out>-cache`` directory.
        options: The build options.
    """
    shutil.rmtree(
        out / "vv" / options.version / VV_NOTEBOOKS_DIR, ignore_errors=True
    )
    if options.vv_results is None and os.environ.get(VV_RESULTS_ENV):
        write_info(
            f"ignoring {VV_RESULTS_ENV}: the report shows the results of "
            "--vv-results DIR only; building without results"
        )
    _build_versioned(
        vv_dir,
        "vv",
        out,
        cache,
        options,
        notebooks=False,
        what="V+V report build (vv/)",
        env=vv_environment(options.vv_results),
    )


def _build_index(out: Path, version: str) -> None:
    """Rebuild the Pagefind index of a build, or warn without Pagefind.

    The index covers the www pages plus ``docs/<version>`` and
    ``vv/<version>`` where they exist.

    Args:
        out: The output root.
        version: The version just built.
    """
    if not pagefind_available():
        write_warning(
            "pagefind is not installed (pip install 'pagefind[bin]~=1.5'); "
            "skipping the search index, the search box falls back to "
            "Sphinx search"
        )
        return
    docs = out / "docs" / version
    vv = out / "vv" / version
    # vv is passed only when there is a report, so the call for a plain
    # website stays what it was.
    extra = {"vv": vv} if version and vv.is_dir() else {}
    pagefind.build_index(out, docs=docs if docs.is_dir() else None, **extra)


def build_website(options: BuildOptions) -> Path:
    """Assemble the website.

    Args:
        options: What to build and where.

    Returns:
        The output directory.

    Raises:
        UsageError: If the source or the version is unusable.
        ToolError: If a Sphinx build or the index build fails.
    """
    www_dir, docs_dir = _validate(options)
    out = options.out.resolve()
    cache = out.parent / f"{out.name}-cache"
    if options.clean:
        for path in (out, cache):
            if path.exists():
                shutil.rmtree(path)
    out.mkdir(parents=True, exist_ok=True)

    if options.target in ("www", "all"):
        shutil.rmtree(out / ".doctrees", ignore_errors=True)
        # www is not tied to a jupedsim version: its notebooks keep the
        # outputs they were committed with and are never executed.
        run_sphinx(
            www_dir,
            out,
            cache / "doctrees-www",
            notebooks=False,
            parallel=False,
            strict=options.strict,
            what="www build (www/)",
        )
    if options.target in ("docs", "all"):
        _build_docs(docs_dir, out, cache, options)
    if options.target == "vv":
        _build_vv(options.source / "vv", out, cache, options)
    # A report build refreshes the index of a website it is added to; on
    # its own (no www pages) there is nothing to search from.
    if options.target == "all" or (
        options.target == "vv" and (out / "index.html").is_file()
    ):
        _build_index(out, options.version)
    if not running_in_github_action():
        write_info(f"serve with: python -m http.server -b localhost -d {out}")
    return out
