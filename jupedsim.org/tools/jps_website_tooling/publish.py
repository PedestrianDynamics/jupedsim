# SPDX-License-Identifier: LGPL-3.0-or-later
"""Publish a documentation or V+V report version, or the www pages, to Pages.

``publish_docs``, ``publish_vv`` and ``publish_www`` work on a clean clone of the Pages
branch (the *checkout*) and a ``build-website`` output (the *build*); the
checkout is reset and cleaned (``git clean -ffdx``) on every attempt, so the
build and this package must live outside it (side by side, as the
workflows check them out).

Pages layout maintained::

    /CNAME, /.nojekyll        never touched
    /docs/index.html          redirect to /docs/stable/
    /docs/stable              relative symlink (versions.write_versions)
    /docs/versions.json       version switcher data (versions.write_versions)
    /docs/vX.Y.Z/             one directory per published version
    /docs/v1x/                hand-curated 1.x archive, never read or written
    /vv/index.html            redirect to /vv/stable/
    /vv/stable, /vv/versions.json, /vv/vX.Y.Z/
                              the V+V report, laid out like the docs
    /pagefind/                search index, rebuilt by every publish
    everything else           the www pages, owned by ``publish_www``

``publish_docs`` replaces ``docs/<version>/`` with ``rsync -a --delete`` (a
doc fix that removed a file removes it here too), rewrites ``docs/stable``
and ``docs/versions.json``, writes the ``docs/index.html`` redirect and
rebuilds the index. ``publish_vv`` does the same for ``vv/`` (the V+V
report). ``publish_www`` replaces everything at the root except ``docs/``,
``vv/``, ``CNAME`` and ``.nojekyll`` and rebuilds the index.

The push loop makes five attempts; before each one the checkout is reset to
the remote tip and the content staged again, so a push rejected by a
competing publisher is retried on top of it (backoff 5, 10, 15, 20 s); after
the last rejection the checkout is reset to the remote tip. An
unchanged tree (the same www build published twice) is not an error: nothing is
committed and ``changed`` is False.

``publish_nightly`` serves a separate site (testing.jupedsim.org), not the
release branch, and does not use the push loop: it stages docs, the report
and the www pages of one ``build-website --target all`` output into the
checkout, after pruning every other ``docs/vX.Y.Z`` and ``vv/vX.Y.Z``
(``docs/v1x`` stays); ``versions.json`` gets site-relative URLs
(``NIGHTLY_SITE``), and ``robots.txt`` (``ROBOTS_NIGHTLY``, nothing indexed)
and ``build.json`` (the source commit, version, time and run) are added at
the root. The result becomes the branch's only commit: one parentless commit
(``git commit-tree``) pushed with ``--force-with-lease`` on the fetched tip,
so a push by anyone else in between fails the publish instead of being
overwritten. A tree that differs from the tip at most in ``pagefind/``
(Pagefind's output order varies from run to run) pushes nothing.
"""

from __future__ import annotations

import datetime
import json
import re
import shutil
import subprocess
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from jps_website_tooling import pagefind, versions
from jps_website_tooling.checkout import check_checkout
from jps_website_tooling.errors import ToolError, UsageError
from jps_website_tooling.git import REFSPEC, REMOTE, check_pages_checkout, git
from jps_website_tooling.out import write_warning

ATTEMPTS = 5
WWW_EXCLUDES: tuple[str, ...] = (
    "/.git",
    "/CNAME",
    "/.nojekyll",
    "/docs",
    "/vv",
    "/pagefind",
)
SHA_RE = re.compile(r"[0-9a-f]{7,40}")
"""A full or abbreviated commit SHA (matched with ``fullmatch``)."""

FULL_SHA_RE = re.compile(r"[0-9a-f]{40}")
"""A full commit SHA (matched with ``fullmatch``); the nightly marker needs one."""

NIGHTLY_SITE = "/"
"""URL prefix of the nightly site's ``versions.json`` (site-relative)."""

PAGEFIND_DIR = "pagefind"
"""The search index directory; ignored when the nightly checks for changes."""

ROBOTS_NIGHTLY = "User-agent: *\nDisallow: /\n"
"""``robots.txt`` of the nightly site: nothing is indexed."""

SOURCE_REPO = "PedestrianDynamics/jupedsim"
"""The source repository ``build.json`` links the commit in."""

_REDIRECT_TEMPLATE = """\
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Redirecting to /{kind}/stable/</title>
<link rel="canonical" href="https://www.jupedsim.org/{kind}/stable/">
<meta name="robots" content="noindex">
<script>location.replace("/{kind}/stable/" + location.search + location.hash)</script>
<meta http-equiv="refresh" content="0; url=/{kind}/stable/">
</head>
<body><a href="/{kind}/stable/">Redirecting to /{kind}/stable/</a></body>
</html>
"""


def redirect_html(kind: versions.Kind) -> str:
    """The ``/<kind>/`` landing page, a redirect to ``/<kind>/stable/``.

    Query and hash are kept.

    Args:
        kind: ``docs`` or ``vv``.

    Returns:
        The HTML document.
    """
    return _REDIRECT_TEMPLATE.format(kind=kind)


# The /docs/ landing page: from the first 2.x release on, /docs/ leads to
# /docs/stable/.
REDIRECT_HTML = redirect_html("docs")

Stage = Callable[[Path], "list[str] | None"]
"""Stages content into the checkout; returns the paths to add (None: all)."""


@dataclass(frozen=True)
class PublishResult:
    """What a publish did.

    Attributes:
        pages_sha: The Pages branch commit now holding the content.
        changed: Whether a new commit was pushed (False: nothing differed).
    """

    pages_sha: str
    changed: bool


def rsync_tree(src: Path, dst: Path, excludes: tuple[str, ...] = ()) -> None:
    """``rsync -a --delete`` of ``src/`` over ``dst/`` (``dst`` is created).

    ``--ignore-times``: a replaced file of the same size whose mtime falls
    into the same second as the old one would otherwise be skipped (both
    trees are freshly written in CI); git decides what changed anyway.

    Args:
        src: Source tree.
        dst: Destination tree.
        excludes: rsync ``--exclude`` patterns, relative to ``dst``.

    Raises:
        ToolError: If rsync exits non-zero.
    """
    # rsync creates only the last path component of the destination.
    dst.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["rsync", "-a", "--delete", "--ignore-times"]
    for pattern in excludes:
        cmd += ["--exclude", pattern]
    cmd += [f"{src}/", f"{dst}/"]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise ToolError(
            f"rsync {src} -> {dst} failed ({result.returncode}):\n"
            f"{result.stderr.strip()}"
        )


def stage_versioned(
    root: Path,
    build: Path,
    version: str,
    kind: versions.Kind,
    *,
    site: str = versions.SITE,
) -> list[str]:
    """Stage ``<kind>/<version>`` and its metadata into the checkout.

    Args:
        root: The Pages checkout.
        build: The ``build-website`` output holding ``<kind>/<version>/``.
        version: The version directory name, e.g. ``v2.0.0``.
        kind: ``docs`` or ``vv``.
        site: URL prefix of ``versions.json`` before ``<kind>/``
            (``versions.SITE`` for a release, ``"/"`` for site-relative
            URLs).

    Returns:
        The paths to ``git add``.

    Raises:
        ToolError: Propagated from rsync, versions or Pagefind.
    """
    rsync_tree(build / kind / version, root / kind / version)
    (root / kind / "index.html").write_text(
        redirect_html(kind), encoding="utf-8"
    )
    versions.write_versions(root / kind, kind, site=site)
    pagefind.build_index(root)
    return [
        f"{kind}/{version}",
        f"{kind}/stable",
        f"{kind}/versions.json",
        f"{kind}/index.html",
        "pagefind",
    ]


def stage_docs(root: Path, build: Path, version: str) -> list[str]:
    """Stage ``docs/<version>`` and the docs metadata into the checkout.

    Args:
        root: The Pages checkout.
        build: The ``build-website`` output holding ``docs/<version>/``.
        version: The version directory name, e.g. ``v2.0.0``.

    Returns:
        The paths to ``git add``.

    Raises:
        ToolError: Propagated from rsync, versions or Pagefind.
    """
    return stage_versioned(root, build, version, "docs")


def stage_vv(root: Path, build: Path, version: str) -> list[str]:
    """Stage ``vv/<version>`` and the report metadata into the checkout.

    Args:
        root: The Pages checkout.
        build: The ``build-website --target vv`` output holding
            ``vv/<version>/``.
        version: The version directory name, e.g. ``v2.0.0``.

    Returns:
        The paths to ``git add``.

    Raises:
        ToolError: Propagated from rsync, versions or Pagefind.
    """
    return stage_versioned(root, build, version, "vv")


def stage_www(root: Path, build: Path) -> None:
    """Replace the www pages at the root, keeping docs/, vv/, CNAME, .nojekyll.

    Args:
        root: The Pages checkout.
        build: The ``build-website --target www`` output.

    Raises:
        ToolError: Propagated from rsync or Pagefind.
    """
    rsync_tree(build, root, WWW_EXCLUDES)
    pagefind.build_index(root)


def prune_versions(root: Path, keep: str) -> list[str]:
    """Remove every ``docs/vX.Y.Z`` and ``vv/vX.Y.Z`` except ``keep``.

    ``docs/v1x`` and anything not named ``vX.Y.Z`` stay. A missing
    ``docs/`` or ``vv/`` is skipped.

    Args:
        root: The Pages checkout (or any tree with ``docs/`` and ``vv/``).
        keep: The version directory that stays, e.g. ``v2.0.0``.

    Returns:
        The removed directories relative to ``root``, sorted.
    """
    removed = []
    for kind in ("docs", "vv"):
        base = root / kind
        if not base.is_dir():
            continue
        for item in base.iterdir():
            if (
                versions.VERSION_DIR.match(item.name)
                and item.name != keep
                and item.is_dir()
                and not item.is_symlink()
            ):
                shutil.rmtree(item)
                removed.append(f"{kind}/{item.name}")
    return sorted(removed)


def nightly_message(source_sha: str, version: str, built_at: str) -> str:
    """The nightly commit's message; ``nightly.yml`` reads the SHA from it.

    Args:
        source_sha: The full source commit.
        version: The version, ``vX.Y.Z``.
        built_at: The build time (ISO 8601).

    Returns:
        ``nightly: master <sha> (<version>, <built_at>)``.
    """
    return f"nightly: master {source_sha} ({version}, {built_at})"


def build_json(
    source_sha: str,
    version: str,
    *,
    built_at: str,
    run_url: str,
    source_repo: str = SOURCE_REPO,
) -> str:
    """The nightly site's ``/build.json``: what is deployed.

    Args:
        source_sha: The full source commit.
        version: The version, ``vX.Y.Z``.
        built_at: The build time (ISO 8601).
        run_url: The workflow run that built it.
        source_repo: ``owner/name`` of the source repository.

    Returns:
        The JSON text (sorted keys, indent 2, trailing newline).
    """
    data = {
        "built_at": built_at,
        "run_url": run_url,
        "source_sha": source_sha,
        "source_url": f"https://github.com/{source_repo}/commit/{source_sha}",
        "version": version,
    }
    return json.dumps(data, indent=2, sort_keys=True) + "\n"


def stage_nightly(
    root: Path,
    build: Path,
    version: str,
    *,
    source_sha: str,
    built_at: str,
    run_url: str,
    source_repo: str = SOURCE_REPO,
) -> list[str]:
    """Stage the whole nightly site into the checkout, without committing.

    Old versions are pruned first, so neither ``versions.json`` nor the
    search index lists them; docs and the report get site-relative
    ``versions.json``; the www pages replace the root; ``robots.txt`` and
    ``build.json`` are written last (the www rsync would delete them).

    Args:
        root: The Pages checkout, reset to the remote tip.
        build: The ``build-website --target all`` output with the report.
        version: The version, ``vX.Y.Z``.
        source_sha: The full source commit.
        built_at: The build time (ISO 8601).
        run_url: The workflow run that built it.
        source_repo: ``owner/name`` of the source repository.

    Returns:
        The pruned directories (``prune_versions``).

    Raises:
        ToolError: Propagated from rsync, versions or Pagefind.
    """
    removed = prune_versions(root, version)
    for kind in ("docs", "vv"):
        stage_versioned(root, build, version, kind, site=NIGHTLY_SITE)
    stage_www(root, build)
    (root / "robots.txt").write_text(ROBOTS_NIGHTLY, encoding="utf-8")
    (root / "build.json").write_text(
        build_json(
            source_sha,
            version,
            built_at=built_at,
            run_url=run_url,
            source_repo=source_repo,
        ),
        encoding="utf-8",
    )
    return removed


def publish(
    checkout: Path,
    stage: Stage,
    message: str | Callable[[], str],
    *,
    attempts: int = ATTEMPTS,
    sleep: Callable[[float], None] = time.sleep,
) -> PublishResult:
    """Stage, commit and push with retries.

    Every attempt starts from the remote tip (fetch, reset, clean; the
    checkout guard's fetch serves the first attempt) and stages again, so a push rejected by a competing publisher is retried on
    top of the competitor's commit.

    Args:
        checkout: A clean clone of the branch to publish to.
        stage: Writes the content into the checkout; returns the paths to
            add, or None for ``git add -A``.
        message: The commit message, or a callable evaluated after staging
            (on every attempt) for messages that depend on what was staged.
        attempts: Number of push attempts.
        sleep: Called with the backoff in seconds between attempts.

    Returns:
        The Pages commit and whether anything was pushed.

    Raises:
        ToolError: If the checkout is unusable, a git call fails, or every
            push was rejected.
    """
    branch = check_pages_checkout(checkout)
    last_error = ""
    for attempt in range(1, attempts + 1):
        if attempt > 1:  # the guard has just fetched for the first attempt
            git(
                checkout,
                "fetch",
                REMOTE,
                REFSPEC.format(remote=REMOTE, branch=branch),
            )
        git(checkout, "reset", "--hard", f"{REMOTE}/{branch}")
        git(checkout, "clean", "-ffdx")
        paths = stage(checkout)
        git(checkout, "add", "-A", *(paths if paths is not None else []))
        staged = git(checkout, "diff", "--cached", "--quiet", check=False)
        if staged.returncode == 0:
            return PublishResult(_head(checkout), False)
        subject = message() if callable(message) else message
        git(checkout, "commit", "-q", "-m", subject)
        pushed = git(checkout, "push", REMOTE, f"HEAD:{branch}", check=False)
        if pushed.returncode == 0:
            return PublishResult(_head(checkout), True)
        last_error = pushed.stderr.strip()
        again = ", retrying" if attempt < attempts else ""
        write_warning(
            f"Push rejected (attempt {attempt}/{attempts}){again}:\n{last_error}"
        )
        if attempt < attempts:
            sleep(attempt * 5)
    # Leave no unpushed commit behind: a re-run in the same checkout would
    # otherwise fail the branch guard with a misleading message.
    git(checkout, "reset", "--hard", f"{REMOTE}/{branch}")
    raise ToolError(
        f"Failed to push to {REMOTE} {branch} after {attempts} attempts; "
        f"last rejection:\n{last_error}"
    )


def _head(checkout: Path) -> str:
    """Read HEAD of a checkout.

    Args:
        checkout: The working tree.

    Returns:
        The commit SHA.
    """
    return git(checkout, "rev-parse", "HEAD").stdout.strip()


def validate_sha(sha: str, what: str) -> str:
    """Check that ``sha`` looks like a (possibly abbreviated) commit SHA.

    Args:
        sha: The commit as given on the command line.
        what: What it is, for the message (``source sha``, ``pages sha``).

    Returns:
        ``sha`` unchanged.

    Raises:
        UsageError: If it is not 7 to 40 lowercase hex digits.
    """
    if not SHA_RE.fullmatch(sha):
        raise UsageError(
            f"{what} {sha!r} is not a commit SHA (7 to 40 hex digits)"
        )
    return sha


def publish_versioned(
    build: Path,
    version: str,
    checkout: Path,
    source_sha: str,
    kind: versions.Kind,
    *,
    sleep: Callable[[float], None] = time.sleep,
) -> PublishResult:
    """Publish ``<kind>/<version>/`` from a build to the Pages branch.

    Args:
        build: The ``build-website`` output.
        version: The version, ``vX.Y.Z``.
        checkout: A clean clone of the Pages branch (checked out).
        source_sha: The source commit the build came from.
        kind: ``docs`` or ``vv``.
        sleep: Backoff function for the retry loop.

    Returns:
        The Pages commit and whether anything was pushed.

    Raises:
        UsageError: Bad version or source sha, unusable build or checkout.
        ToolError: A failing step in the loop.
    """
    if not versions.VERSION_DIR.match(version):
        raise UsageError(f"version {version!r} is not of the form vX.Y.Z")
    validate_sha(source_sha, "source sha")
    build = build.resolve()
    if not (build / kind / version / "index.html").is_file():
        raise UsageError(
            f"{build} has no {kind}/{version}/index.html (built with a "
            "different version, or not a build-website output)"
        )
    root = check_checkout(checkout, build)
    return publish(
        root,
        lambda tree: stage_versioned(tree, build, version, kind),
        f"{kind}: publish {version} ({source_sha[:9]})",
        sleep=sleep,
    )


def publish_docs(
    build: Path,
    version: str,
    checkout: Path,
    source_sha: str,
    *,
    sleep: Callable[[float], None] = time.sleep,
) -> PublishResult:
    """Publish ``docs/<version>/`` from a build to the Pages branch.

    Args:
        build: The ``build-website`` output.
        version: The docs version, ``vX.Y.Z``.
        checkout: A clean clone of the Pages branch (checked out).
        source_sha: The source commit the build came from.
        sleep: Backoff function for the retry loop.

    Returns:
        The Pages commit and whether anything was pushed.

    Raises:
        UsageError: Bad version or source sha, unusable build or checkout.
        ToolError: A failing step in the loop.
    """
    return publish_versioned(
        build, version, checkout, source_sha, "docs", sleep=sleep
    )


def publish_vv(
    build: Path,
    version: str,
    checkout: Path,
    source_sha: str,
    *,
    sleep: Callable[[float], None] = time.sleep,
) -> PublishResult:
    """Publish the V+V report ``vv/<version>/`` from a build to Pages.

    Args:
        build: The ``build-website --target vv`` output.
        version: The report version, ``vX.Y.Z``.
        checkout: A clean clone of the Pages branch (checked out).
        source_sha: The source commit the build came from.
        sleep: Backoff function for the retry loop.

    Returns:
        The Pages commit and whether anything was pushed.

    Raises:
        UsageError: Bad version or source sha, unusable build or checkout.
        ToolError: A failing step in the loop.
    """
    return publish_versioned(
        build, version, checkout, source_sha, "vv", sleep=sleep
    )


def publish_www(
    build: Path,
    checkout: Path,
    source_sha: str,
    *,
    sleep: Callable[[float], None] = time.sleep,
) -> PublishResult:
    """Publish the www pages from a build to the Pages branch.

    Args:
        build: The ``build-website --target www`` output.
        checkout: A clean clone of the Pages branch (checked out).
        source_sha: The source commit the build came from.
        sleep: Backoff function for the retry loop.

    Returns:
        The Pages commit and whether anything was pushed.

    Raises:
        UsageError: Bad source sha, unusable build or checkout.
        ToolError: A failing step in the loop.
    """
    validate_sha(source_sha, "source sha")
    build = build.resolve()
    if not (build / "index.html").is_file():
        raise UsageError(f"{build} has no index.html (not a www build)")
    root = check_checkout(checkout, build)

    def stage(tree: Path) -> None:
        """Stage the www pages; everything is added (``git add -A``).

        Args:
            tree: The Pages checkout.
        """
        stage_www(tree, build)

    return publish(
        root,
        stage,
        f"www: publish {source_sha[:9]}",
        sleep=sleep,
    )


def publish_nightly(
    build: Path,
    version: str,
    checkout: Path,
    source_sha: str,
    *,
    built_at: str,
    run_url: str,
    source_repo: str = SOURCE_REPO,
) -> PublishResult:
    """Publish a whole site as the only commit of the checked-out branch.

    The checkout is reset to the remote tip (the *lease*), the site is
    staged (``stage_nightly``) and committed as one parentless commit
    (``git commit-tree``), which replaces the branch with
    ``--force-with-lease``: a push by anyone else since the fetch makes
    the publish fail, never overwritten. Nothing is pushed when the tip is
    already a single commit whose tree differs at most in ``pagefind/``
    (Pagefind writes the same index in a different order on every run).
    ``build.json`` carries ``built_at`` and ``run_url``, so a rerun of an
    unchanged source from a new workflow run still publishes; only the
    workflow's ``check`` job skips unchanged sources. No retry loop: the
    nightly is the branch's only writer.

    Args:
        build: The ``build-website --target all`` output with the report
            (``index.html``, ``docs/<version>/``, ``vv/<version>/``).
        version: The version, ``vX.Y.Z``.
        checkout: A clean clone of the branch to publish to (checked out).
        source_sha: The full (40 hex) source commit.
        built_at: The build time, ISO 8601 with a time zone.
        run_url: The ``https`` URL of the workflow run.
        source_repo: ``owner/name`` of the source repository.

    Returns:
        The branch's commit and whether it was pushed.

    Raises:
        UsageError: Bad version, SHA, time or URL; unusable build or
            checkout.
        ToolError: A failing git or staging step, or a rejected push:
            the branch moved since the fetch (failed lease), or the remote
            refused it (protection, hook, missing write access).
    """
    if not versions.VERSION_DIR.match(version):
        raise UsageError(f"version {version!r} is not of the form vX.Y.Z")
    if not FULL_SHA_RE.fullmatch(source_sha):
        raise UsageError(
            f"source sha {source_sha!r} is not a full commit SHA (40 hex digits)"
        )
    try:
        when = datetime.datetime.fromisoformat(built_at)
    except ValueError:
        when = None
    if when is None or when.tzinfo is None:
        raise UsageError(
            f"built_at {built_at!r} is not an ISO 8601 time with a zone"
        )
    if not run_url.startswith("https://"):
        raise UsageError(f"run_url {run_url!r} is not an https URL")
    build = build.resolve()
    for rel in (
        "index.html",
        f"docs/{version}/index.html",
        f"vv/{version}/index.html",
    ):
        if not (build / rel).is_file():
            raise UsageError(
                f"{build} has no {rel} (not a build-website --target all "
                "output with the report, or another version)"
            )
    root = check_checkout(checkout, build)
    branch = check_pages_checkout(root)
    lease = git(root, "rev-parse", f"{REMOTE}/{branch}").stdout.strip()
    git(root, "reset", "--hard", lease)
    git(root, "clean", "-ffdx")
    stage_nightly(
        root,
        build,
        version,
        source_sha=source_sha,
        built_at=built_at,
        run_url=run_url,
        source_repo=source_repo,
    )
    git(root, "add", "-A")
    tree = git(root, "write-tree").stdout.strip()
    tip = git(root, "cat-file", "-p", lease).stdout
    # In a shallow clone the parent lines are still in the commit object.
    parentless = not any(
        line.startswith("parent ") for line in tip.splitlines()
    )
    # The index of unchanged pages is unchanged in content, but Pagefind
    # writes it in hash-map order: compare everything outside pagefind/.
    same_pages = (
        git(
            root,
            "diff-tree",
            "--quiet",
            "-r",
            lease,
            tree,
            "--",
            ".",
            f":(exclude){PAGEFIND_DIR}",
            check=False,
        ).returncode
        == 0
    )
    if parentless and same_pages:
        git(root, "reset", "--hard", lease)
        git(root, "clean", "-ffdx")
        return PublishResult(lease, False)
    commit = git(
        root,
        "commit-tree",
        tree,
        "-m",
        nightly_message(source_sha, version, built_at),
    ).stdout.strip()
    pushed = git(
        root,
        "push",
        f"--force-with-lease=refs/heads/{branch}:{lease}",
        REMOTE,
        f"{commit}:refs/heads/{branch}",
        check=False,
    )
    if pushed.returncode != 0:
        git(root, "reset", "--hard", lease)
        git(root, "clean", "-ffdx")
        stderr = pushed.stderr.strip()
        # git marks a failed lease "(stale info)"; anything else (branch
        # protection, a hook, a token without write access) is reported as
        # it is, not as a competing push.
        if "(stale info)" in stderr:
            raise ToolError(
                f"push to {REMOTE} {branch} rejected: the branch moved since "
                f"it was fetched ({lease[:9]}); nothing was overwritten. The "
                f"next run starts from the new tip.\n{stderr}"
            )
        raise ToolError(
            f"push to {REMOTE} {branch} failed; nothing was overwritten:\n"
            f"{stderr}"
        )
    git(root, "reset", "--hard", commit)
    return PublishResult(commit, True)
