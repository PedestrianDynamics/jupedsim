# SPDX-License-Identifier: LGPL-3.0-or-later
"""Nightly publishing: pruning, the single commit, the lease, the CLI."""

import json
import shutil
from pathlib import Path

import pytest
from jps_website_tooling import pagefind
from jps_website_tooling.cli import main
from jps_website_tooling.errors import ToolError, UsageError
from jps_website_tooling.publish import (
    NIGHTLY_SITE,
    ROBOTS_NIGHTLY,
    build_json,
    nightly_message,
    prune_versions,
    publish_docs,
    publish_nightly,
    publish_vv,
)
from tests.conftest import SOURCE_SHA, PagesRepo, page, run_git, write

BUILT_AT = "2026-12-08T01:12:00Z"
RUN_URL = "https://github.com/PedestrianDynamics/jupedsim/actions/runs/1"


@pytest.fixture
def stub_pagefind(monkeypatch: pytest.MonkeyPatch) -> list[Path]:
    """Replace the indexer with a stub; returns the roots it was called on.

    Args:
        monkeypatch: Pytest's attribute patcher.

    Returns:
        The list the stub appends each indexed root to.
    """
    calls: list[Path] = []

    def fake_build_index(root: Path) -> Path:
        calls.append(root)
        shutil.rmtree(root / "pagefind", ignore_errors=True)
        write(root / "pagefind" / "stub.txt", "pagefind stub\n")
        return root / "pagefind"

    monkeypatch.setattr(pagefind, "build_index", fake_build_index)
    return calls


def site_build(tmp: Path, version: str = "v2.0.0") -> Path:
    """A ``build-website --target all`` output with docs and the report.

    Args:
        tmp: Parent directory.
        version: The version directory name.

    Returns:
        The build directory.
    """
    build = tmp / f"site-{version}"
    write(build / "index.html", page("home"))
    write(build / "articles/index.html", page("articles"))
    write(build / "docs" / version / "index.html", page("docs"))
    write(build / "vv" / version / "index.html", page("report"))
    return build


def nightly(repo: PagesRepo, build: Path, version: str = "v2.0.0"):
    """Publish ``build`` with the test defaults.

    Args:
        repo: The Pages repository fixture.
        build: The build-website output.
        version: The version.

    Returns:
        What the publish did.
    """
    return publish_nightly(
        build,
        version,
        repo.checkout,
        SOURCE_SHA,
        built_at=BUILT_AT,
        run_url=RUN_URL,
    )


def commit_count(repo: PagesRepo) -> int:
    """Count the commits of the published branch on origin.

    Args:
        repo: The Pages repository fixture.

    Returns:
        The number of commits reachable from the branch.
    """
    return int(run_git(["rev-list", "--count", repo.branch], repo.bare))


def test_prune_versions(tmp_path: Path) -> None:
    for rel in ("docs/v1.9.0", "docs/v2.0.0", "docs/v1x/v1.4.2", "vv/v1.9.0"):
        write(tmp_path / rel / "index.html", page("x"))
    (tmp_path / "docs/stable").symlink_to("v1.9.0", target_is_directory=True)
    assert prune_versions(tmp_path, "v2.0.0") == ["docs/v1.9.0", "vv/v1.9.0"]
    assert (tmp_path / "docs/v2.0.0/index.html").is_file()
    assert (tmp_path / "docs/v1x/v1.4.2/index.html").is_file()
    assert not (tmp_path / "vv/v1.9.0").exists()
    assert prune_versions(tmp_path, "v2.0.0") == []
    assert prune_versions(tmp_path / "missing", "v2.0.0") == []


def test_build_json_and_message() -> None:
    text = build_json(SOURCE_SHA, "v2.0.0", built_at=BUILT_AT, run_url=RUN_URL)
    assert text.endswith("}\n")
    assert json.loads(text) == {
        "built_at": BUILT_AT,
        "run_url": RUN_URL,
        "source_sha": SOURCE_SHA,
        "source_url": "https://github.com/PedestrianDynamics/jupedsim/commit/"
        + SOURCE_SHA,
        "version": "v2.0.0",
    }
    assert list(json.loads(text)) == sorted(json.loads(text))
    assert nightly_message(SOURCE_SHA, "v2.0.0", BUILT_AT) == (
        f"nightly: master {SOURCE_SHA} (v2.0.0, {BUILT_AT})"
    )


def test_publish_nightly_single_commit(
    pages_repo: PagesRepo, tmp_path: Path, stub_pagefind: list[Path]
) -> None:
    old = tmp_path / "old"
    write(old / "index.html", page("old"))
    write(old / "docs/v1.9.0/index.html", page("olddocs"))
    write(old / "vv/v1.9.0/index.html", page("oldreport"))
    publish_docs(old, "v1.9.0", pages_repo.checkout, SOURCE_SHA)
    publish_vv(old, "v1.9.0", pages_repo.checkout, SOURCE_SHA)
    assert commit_count(pages_repo) == 3
    result = nightly(pages_repo, site_build(tmp_path))
    assert result.changed and result.pages_sha == pages_repo.tip()
    assert commit_count(pages_repo) == 1
    assert pages_repo.message() == nightly_message(
        SOURCE_SHA, "v2.0.0", BUILT_AT
    )
    tree = pages_repo.tree()
    for kept in ("CNAME", ".nojekyll", "docs/v1x/v1.4.2/index.html"):
        assert (tree / kept).exists(), kept
    for gone in ("old.html", "docs/v1.9.0", "vv/v1.9.0"):
        assert not (tree / gone).exists(), gone
    assert (tree / "index.html").read_text() == page("home")
    assert (tree / "articles/index.html").is_file()
    for kind in ("docs", "vv"):
        assert (tree / kind / "v2.0.0/index.html").is_file()
        assert (tree / kind / "stable").readlink() == Path("v2.0.0")
        content = json.loads((tree / kind / "versions.json").read_text())
        assert [e["url"] for e in content] == [
            f"{NIGHTLY_SITE}{kind}/stable/",
            f"{NIGHTLY_SITE}{kind}/v2.0.0/",
        ]
        assert (tree / kind / "index.html").is_file()
    assert (tree / "robots.txt").read_text() == ROBOTS_NIGHTLY
    info = json.loads((tree / "build.json").read_text())
    assert info["source_sha"] == SOURCE_SHA and info["version"] == "v2.0.0"
    assert (tree / "pagefind/stub.txt").is_file()
    # The last index covers the final tree (after the www pages).
    assert stub_pagefind[-1] == pages_repo.checkout.resolve()
    assert run_git(["status", "--porcelain"], pages_repo.checkout) == ""


def test_publish_nightly_unchanged(
    pages_repo: PagesRepo, tmp_path: Path, stub_pagefind: list[Path]
) -> None:
    build = site_build(tmp_path)
    first = nightly(pages_repo, build)
    second = nightly(pages_repo, build)
    assert first.changed and not second.changed
    assert second.pages_sha == first.pages_sha == pages_repo.tip()
    assert commit_count(pages_repo) == 1


def test_publish_nightly_unchanged_despite_index_order(
    pages_repo: PagesRepo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Pagefind 1.5 writes its filter index in hash-map order, so the same
    # pages give differently named index files on every run.
    runs: list[Path] = []

    def unstable_build_index(root: Path) -> Path:
        runs.append(root)
        shutil.rmtree(root / "pagefind", ignore_errors=True)
        write(root / "pagefind" / f"filter/en_{len(runs)}.pf_filter", "x\n")
        return root / "pagefind"

    monkeypatch.setattr(pagefind, "build_index", unstable_build_index)
    build = site_build(tmp_path)
    first = nightly(pages_repo, build)
    second = nightly(pages_repo, build)
    assert first.changed and not second.changed
    assert second.pages_sha == first.pages_sha == pages_repo.tip()
    assert commit_count(pages_repo) == 1
    assert run_git(["status", "--porcelain"], pages_repo.checkout) == ""
    # A changed page is still published, with its new index.
    write(build / "articles/index.html", page("articles, edited"))
    third = nightly(pages_repo, build)
    assert third.changed and third.pages_sha == pages_repo.tip()
    assert commit_count(pages_repo) == 1
    assert (
        pages_repo.tree() / f"pagefind/filter/en_{len(runs)}.pf_filter"
    ).is_file()


def test_publish_nightly_lease(
    pages_repo: PagesRepo,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pushed: list[bool] = []

    def racing_build_index(root: Path) -> Path:
        if not pushed:  # someone pushes while the nightly stages
            pages_repo.push_competitor("late.html")
            pushed.append(True)
        write(root / "pagefind" / "stub.txt", "pagefind stub\n")
        return root / "pagefind"

    monkeypatch.setattr(pagefind, "build_index", racing_build_index)
    with pytest.raises(
        ToolError, match="the branch moved since it was fetched"
    ):
        nightly(pages_repo, site_build(tmp_path))
    assert pages_repo.message() == "competitor late.html"
    assert run_git(["status", "--porcelain"], pages_repo.checkout) == ""


def test_publish_nightly_other_rejection(
    pages_repo: PagesRepo, tmp_path: Path, stub_pagefind: list[Path]
) -> None:
    # A rejection that is not the lease (protection, hook, token) must not
    # be reported as a moved branch.
    hook = pages_repo.bare / "hooks" / "pre-receive"
    hook.write_text("#!/bin/sh\necho 'refused by policy' >&2\nexit 1\n")
    hook.chmod(0o755)
    tip = pages_repo.tip()
    with pytest.raises(ToolError) as info:
        nightly(pages_repo, site_build(tmp_path))
    message = str(info.value)
    assert "nothing was overwritten" in message
    assert "refused by policy" in message
    assert "moved" not in message
    assert pages_repo.tip() == tip
    assert run_git(["status", "--porcelain"], pages_repo.checkout) == ""


def test_publish_nightly_refuses_bad_input(
    pages_repo: PagesRepo, tmp_path: Path, stub_pagefind: list[Path]
) -> None:
    build = site_build(tmp_path)
    tip = pages_repo.tip()
    good = dict(built_at=BUILT_AT, run_url=RUN_URL)
    checkout = pages_repo.checkout
    with pytest.raises(UsageError, match="vX.Y.Z"):
        publish_nightly(build, "2.0.0", checkout, SOURCE_SHA, **good)
    with pytest.raises(UsageError, match="40"):
        publish_nightly(build, "v2.0.0", checkout, SOURCE_SHA[:9], **good)
    with pytest.raises(UsageError, match="built_at"):
        publish_nightly(
            build, "v2.0.0", checkout, SOURCE_SHA,
            built_at="yesterday", run_url=RUN_URL,
        )  # fmt: skip
    with pytest.raises(UsageError, match="built_at"):
        publish_nightly(
            build, "v2.0.0", checkout, SOURCE_SHA,
            built_at="2026-12-08T01:12:00", run_url=RUN_URL,
        )  # fmt: skip
    with pytest.raises(UsageError, match="run_url"):
        publish_nightly(
            build, "v2.0.0", checkout, SOURCE_SHA,
            built_at=BUILT_AT, run_url="http://example.org/run",
        )  # fmt: skip
    shutil.rmtree(build / "vv")
    with pytest.raises(UsageError, match="vv/v2.0.0/index.html"):
        publish_nightly(build, "v2.0.0", checkout, SOURCE_SHA, **good)
    assert pages_repo.tip() == tip


def test_cli_publish_nightly(
    pages_repo: PagesRepo,
    tmp_path: Path,
    stub_pagefind: list[Path],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "gh-out"))
    args = [
        "publish",
        "nightly",
        "--build",
        str(site_build(tmp_path)),
        "--version",
        "v2.0.0",
        "--checkout",
        str(pages_repo.checkout),
        "--source-sha",
        SOURCE_SHA,
        "--built-at",
        BUILT_AT,
        "--run-url",
        RUN_URL,
    ]
    assert main(args) == 0
    tip = pages_repo.tip()
    assert f"pages_sha={tip}\nchanged=true\n" in capsys.readouterr().out
    assert main(args) == 0
    assert f"pages_sha={tip}\nchanged=false\n" in capsys.readouterr().out
    assert main(["publish", "nightly"]) == 2
    assert main([*args[:5], "2.0.0", *args[6:]]) == 2
