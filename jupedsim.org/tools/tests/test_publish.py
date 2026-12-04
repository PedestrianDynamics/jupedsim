# SPDX-License-Identifier: LGPL-3.0-or-later
"""Publishing: docs and www staging, the push-retry loop, the guards."""

import json
import shutil
from pathlib import Path

import pytest
from jps_website_tooling import pagefind
from jps_website_tooling.checkout import check_checkout
from jps_website_tooling.cli import main
from jps_website_tooling.errors import ToolError, UsageError
from jps_website_tooling.git import check_pages_checkout
from jps_website_tooling.publish import (
    REDIRECT_HTML,
    WWW_EXCLUDES,
    PublishResult,
    publish,
    publish_docs,
    publish_vv,
    publish_www,
    redirect_html,
    rsync_tree,
    stage_docs,
)
from tests.conftest import (
    PAGES_BRANCH,
    SOURCE_SHA,
    PagesRepo,
    page,
    run_git,
    write,
)


@pytest.fixture
def stub_pagefind(monkeypatch: pytest.MonkeyPatch) -> None:
    """Replace the indexer: the old index is replaced by a stub file.

    Args:
        monkeypatch: Pytest's attribute patcher.
    """

    def fake_build_index(root: Path) -> Path:
        shutil.rmtree(root / "pagefind", ignore_errors=True)
        write(root / "pagefind" / "stub.txt", "pagefind stub\n")
        return root / "pagefind"

    monkeypatch.setattr(pagefind, "build_index", fake_build_index)


def docs_build(tmp: Path, version: str, files: dict[str, str]) -> Path:
    """A build-website output with ``docs/<version>/`` holding ``files``.

    Args:
        tmp: Parent directory.
        version: The docs version directory name.
        files: Relative path to content, under ``docs/<version>/``.

    Returns:
        The build directory.
    """
    build = tmp / "docs-build"
    write(build / "index.html", page("buildsite"))
    for rel, content in files.items():
        write(build / "docs" / version / rel, content)
    return build


def www_build(tmp: Path, files: dict[str, str]) -> Path:
    """A ``build-website --target www`` output holding ``files``.

    Args:
        tmp: Parent directory.
        files: Relative path to content.

    Returns:
        The build directory.
    """
    build = tmp / "www-build"
    for rel, content in files.items():
        write(build / rel, content)
    return build


def snapshot(root: Path) -> dict[str, bytes]:
    """Map every file under ``root`` to its content.

    Args:
        root: The directory to read.

    Returns:
        Relative POSIX path to file bytes, for comparing two trees.
    """
    return {
        str(p.relative_to(root).as_posix()): p.read_bytes()
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def docs(
    repo: PagesRepo, build: Path, version: str = "v2.0.0", sha: str = SOURCE_SHA
) -> PublishResult:
    """Publish docs with the fixture defaults.

    Args:
        repo: The Pages repository fixture.
        build: The build-website output.
        version: The docs version.
        sha: The source commit.

    Returns:
        What the publish did.
    """
    return publish_docs(build, version, repo.checkout, sha)


def test_version_rejected(
    pages_repo: PagesRepo, tmp_path: Path, stub_pagefind: None
) -> None:
    build = docs_build(tmp_path, "v2.0.0", {"index.html": page("x")})
    tip = pages_repo.tip()
    with pytest.raises(UsageError, match="vX.Y.Z"):
        docs(pages_repo, build, version="2.0.0")
    assert pages_repo.tip() == tip


def test_source_sha_rejected(
    pages_repo: PagesRepo, tmp_path: Path, stub_pagefind: None
) -> None:
    build = docs_build(tmp_path, "v2.0.0", {"index.html": page("x")})
    tip = pages_repo.tip()
    with pytest.raises(UsageError, match="source sha"):
        docs(pages_repo, build, sha="refs/heads/master")
    build_www = www_build(tmp_path, {"index.html": page("home")})
    with pytest.raises(UsageError, match="source sha"):
        publish_www(build_www, pages_repo.checkout, "ABC")
    with pytest.raises(UsageError, match="source sha"):
        docs(pages_repo, build, sha=SOURCE_SHA + "\n")
    assert pages_repo.tip() == tip


def test_docs_refuses_bad_build(
    pages_repo: PagesRepo, tmp_path: Path, stub_pagefind: None
) -> None:
    build = docs_build(tmp_path, "v2.0.1", {"index.html": page("x")})
    with pytest.raises(UsageError, match="docs/v2.0.0/index.html"):
        docs(pages_repo, build)


def test_www_refuses_bad_build(
    pages_repo: PagesRepo, tmp_path: Path, stub_pagefind: None
) -> None:
    build = www_build(tmp_path, {"about.html": page("x")})
    with pytest.raises(UsageError, match="index.html"):
        publish_www(build, pages_repo.checkout, SOURCE_SHA)


def test_refuses_nested_layout(
    pages_repo: PagesRepo, tmp_path: Path, stub_pagefind: None
) -> None:
    build = docs_build(
        pages_repo.checkout / "artifact", "v2.0.0", {"index.html": page("x")}
    )
    tip = pages_repo.tip()
    with pytest.raises(UsageError, match="inside the checkout"):
        docs(pages_repo, build)
    assert (build / "docs/v2.0.0/index.html").is_file()
    assert pages_repo.tip() == tip


def test_publish_refuses_source_checkout(
    pages_repo: PagesRepo, tmp_path: Path, stub_pagefind: None
) -> None:
    # The source repository on a pushed branch, with work in it: refused by
    # its layout before anything is reset or cleaned.
    src = tmp_path / "src"
    run_git(["clone", "-q", str(pages_repo.bare), str(src)], tmp_path)
    run_git(["checkout", "-q", "--orphan", "master"], src)
    write(src / "jupedsim.org" / "tools" / "pyproject.toml", "[project]\n")
    write(src / "README", "source\n")
    run_git(["add", "-A"], src)
    run_git(["commit", "-q", "-m", "src"], src)
    run_git(["push", "-q", "-u", "origin", "master"], src)
    write(src / "notes.txt", "untracked work\n")
    build = docs_build(tmp_path, "v2.0.0", {"index.html": page("x")})
    tip = pages_repo.tip()
    with pytest.raises(ToolError, match="source repository"):
        publish_docs(build, "v2.0.0", src, SOURCE_SHA)
    assert (src / "notes.txt").read_text() == "untracked work\n"
    assert (src / "README").is_file()
    assert pages_repo.tip() == tip


def test_publish_refuses_dirty_pages_checkout(
    pages_repo: PagesRepo, tmp_path: Path, stub_pagefind: None
) -> None:
    write(pages_repo.checkout / "wip.html", page("wip"))
    build = docs_build(tmp_path, "v2.0.0", {"index.html": page("x")})
    tip = pages_repo.tip()
    with pytest.raises(ToolError, match="wip.html"):
        docs(pages_repo, build)
    assert (pages_repo.checkout / "wip.html").is_file()
    assert pages_repo.tip() == tip


def test_docs_publish(
    pages_repo: PagesRepo, tmp_path: Path, stub_pagefind: None
) -> None:
    build = docs_build(
        tmp_path,
        "v2.0.0",
        {"index.html": page("two"), "api/index.html": page("api")},
    )
    result = publish_docs(build, "v2.0.0", pages_repo.checkout, SOURCE_SHA)
    assert result.changed and result.pages_sha == pages_repo.tip()
    assert pages_repo.message() == "docs: publish v2.0.0 (abcdef123)"
    tree = pages_repo.tree()
    assert (tree / "docs/v2.0.0/api/index.html").read_text() == page("api")
    assert (tree / "docs/stable").readlink() == Path("v2.0.0")
    names = [
        e["name"] for e in json.loads((tree / "docs/versions.json").read_text())
    ]
    assert names == ["stable", "v2.0.0"]
    redirect = (tree / "docs/index.html").read_text()
    # The /docs/ stub forwards query and hash.
    assert (
        'location.replace("/docs/stable/" + location.search + location.hash)'
        in redirect
    )
    assert 'content="0; url=/docs/stable/"' in redirect
    assert (tree / "pagefind/stub.txt").is_file()
    for kept in (
        "CNAME",
        ".nojekyll",
        "old.html",
        "docs/v1x/v1.4.2/index.html",
        "docs/v1x/versions.json",
    ):
        assert (tree / kept).exists()
    # The build's www pages are not published by docs.
    assert not (tree / "index.html").exists()


def test_docs_replaces_existing_version_dir(
    pages_repo: PagesRepo, tmp_path: Path, stub_pagefind: None
) -> None:
    first = docs_build(
        tmp_path / "a",
        "v2.0.0",
        {"index.html": page("x"), "stale.html": page("stale")},
    )
    docs(pages_repo, first)
    assert (pages_repo.tree() / "docs/v2.0.0/stale.html").is_file()
    second = docs_build(tmp_path / "b", "v2.0.0", {"index.html": page("y")})
    docs(pages_repo, second)
    tree = pages_repo.tree()
    assert not (tree / "docs/v2.0.0/stale.html").exists()
    assert (tree / "docs/v2.0.0/index.html").read_text() == page("y")


def test_docs_push_retried_after_rejection(
    pages_repo: PagesRepo,
    tmp_path: Path,
    stub_pagefind: None,
    capsys: pytest.CaptureFixture[str],
) -> None:
    build = docs_build(tmp_path, "v2.0.0", {"index.html": page("x")})
    slept: list[float] = []
    calls = {"n": 0}

    def stage(root: Path) -> list[str]:
        calls["n"] += 1
        if calls["n"] == 1:
            pages_repo.push_competitor("competitor.html")
        return stage_docs(root, build, "v2.0.0")

    result = publish(
        pages_repo.checkout,
        stage,
        "docs: publish v2.0.0 (abcdef123)",
        sleep=slept.append,
    )
    assert result.changed and calls["n"] == 2 and slept == [5]
    tree = pages_repo.tree()
    assert (tree / "competitor.html").is_file()
    assert (tree / "docs/v2.0.0/index.html").is_file()
    out = capsys.readouterr().out
    assert "Push rejected (attempt 1/5), retrying" in out
    # git's own reason follows the headline.
    assert "[rejected]" in out and "fetch first" in out


def test_docs_gives_up_after_five_rejections(
    pages_repo: PagesRepo, tmp_path: Path, stub_pagefind: None
) -> None:
    build = docs_build(tmp_path, "v2.0.0", {"index.html": page("x")})
    slept: list[float] = []
    calls = {"n": 0}

    def stage(root: Path) -> list[str]:
        calls["n"] += 1
        pages_repo.push_competitor(f"competitor{calls['n']}.html")
        return stage_docs(root, build, "v2.0.0")

    with pytest.raises(ToolError, match=r"(?s)after 5 attempts.*\[rejected\]"):
        publish(
            pages_repo.checkout,
            stage,
            "docs: publish v2.0.0 (abcdef123)",
            sleep=slept.append,
        )
    assert slept == [5, 10, 15, 20]
    assert pages_repo.message() == "competitor competitor5.html"
    # No unpushed commit is left behind (HEAD is inside the remote history,
    # at the last fetched tip), so a re-run passes the guard.
    run_git(["fetch", "-q"], pages_repo.checkout)
    run_git(
        ["merge-base", "--is-ancestor", "HEAD", pages_repo.tip()],
        pages_repo.checkout,
    )
    assert run_git(["status", "--porcelain"], pages_repo.checkout) == ""
    check_pages_checkout(pages_repo.checkout)


def test_www_publish_replaces_root_only(
    pages_repo: PagesRepo, tmp_path: Path, stub_pagefind: None
) -> None:
    docs(pages_repo, docs_build(tmp_path, "v2.0.0", {"index.html": page("d")}))
    before = pages_repo.tree()
    build = www_build(
        tmp_path,
        {"index.html": page("home"), "articles/index.html": page("a")},
    )
    result = publish_www(build, pages_repo.checkout, SOURCE_SHA)
    assert result.changed and result.pages_sha == pages_repo.tip()
    assert pages_repo.message() == "www: publish abcdef123"
    tree = pages_repo.tree()
    assert not (tree / "old.html").exists()
    assert (tree / "articles/index.html").is_file()
    for kept in ("CNAME", ".nojekyll"):
        assert (tree / kept).read_text() == (before / kept).read_text()
    # docs/ is untouched by a www publish: same files, same contents.
    for sub in ("docs/v2.0.0", "docs/v1x"):
        assert snapshot(tree / sub) == snapshot(before / sub)
    assert (tree / "docs/stable").readlink() == Path("v2.0.0")
    assert (tree / "pagefind/stub.txt").is_file()


def test_www_unchanged_is_not_an_error(
    pages_repo: PagesRepo, tmp_path: Path, stub_pagefind: None
) -> None:
    build = www_build(tmp_path, {"index.html": page("home")})
    first = publish_www(build, pages_repo.checkout, SOURCE_SHA)
    second = publish_www(build, pages_repo.checkout, SOURCE_SHA)
    assert first.changed and not second.changed
    assert second.pages_sha == first.pages_sha == pages_repo.tip()


def test_check_checkout_allows_package_inside(tmp_path: Path) -> None:
    # `tag` runs against the source checkout, which holds this package when
    # it is used uninstalled (CMake, PYTHONPATH); only the build matters.
    tools = Path(__file__).resolve().parents[1]
    assert check_checkout(tools) == tools
    with pytest.raises(UsageError, match="does not exist"):
        check_checkout(tmp_path / "missing")
    (tmp_path / "pages").mkdir()
    with pytest.raises(UsageError, match="inside the checkout"):
        check_checkout(tmp_path / "pages", tmp_path / "pages" / "build")


def test_rsync_tree_excludes_and_deletes(tmp_path: Path) -> None:
    src, dst = tmp_path / "src", tmp_path / "dst"
    write(src / "a", "new\n")
    write(src / "sub" / "b", "b\n")
    write(dst / "a", "old\n")
    write(dst / "stale", "stale\n")
    write(dst / "docs" / "x", "x\n")
    write(dst / "pagefind" / "y", "y\n")
    rsync_tree(src, dst, WWW_EXCLUDES)
    assert (dst / "a").read_text() == "new\n"
    assert (dst / "sub" / "b").is_file()
    assert not (dst / "stale").exists()
    assert (dst / "docs" / "x").is_file() and (dst / "pagefind" / "y").is_file()


def test_cli_publish_outputs(
    pages_repo: PagesRepo,
    tmp_path: Path,
    stub_pagefind: None,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    target = tmp_path / "gh-out"
    monkeypatch.setenv("GITHUB_OUTPUT", str(target))
    build = www_build(tmp_path, {"index.html": page("home")})
    args = [
        "publish",
        "www",
        "--build",
        str(build),
        "--checkout",
        str(pages_repo.checkout),
        "--source-sha",
        SOURCE_SHA,
    ]
    assert main(args) == 0
    tip = pages_repo.tip()
    assert f"pages_sha={tip}\nchanged=true\n" in capsys.readouterr().out
    assert main(args) == 0  # the same www build again
    assert f"pages_sha={tip}\nchanged=false\n" in capsys.readouterr().out
    assert target.read_text().count("pages_sha=") == 2
    assert main(["publish"]) == 2
    bad_version = [
        "publish",
        "docs",
        "--build",
        str(build),
        "--version",
        "nope",
        "--checkout",
        str(pages_repo.checkout),
        "--source-sha",
        SOURCE_SHA,
    ]
    assert main(bad_version) == 2


def test_publish_real_pagefind(pages_repo: PagesRepo, tmp_path: Path) -> None:
    # The real indexer over a published tree: www pages and docs/stable
    # (the published version) are indexed, docs/v1x is not.
    from tests.test_pagefind import fragments

    docs(
        pages_repo,
        docs_build(tmp_path, "v2.0.0", {"index.html": page("pptwozero")}),
    )
    tree = pages_repo.tree()
    assert (tree / "pagefind" / "pagefind.js").is_file()
    found = fragments(tree / "pagefind")
    text = " ".join(content for _, content in found)
    # docs/stable is indexed as its own URL with the published version's text.
    assert [c for u, c in found if u == "/docs/stable/"] == ["pptwozero."]
    assert "oldpage" in text
    assert "archive" not in text

    publish_www(
        www_build(
            tmp_path,
            {"index.html": page("home"), "articles/a.html": page("pparticle")},
        ),
        pages_repo.checkout,
        SOURCE_SHA,
    )
    text = " ".join(c for _, c in fragments(pages_repo.tree() / "pagefind"))
    assert "pparticle" in text and "pptwozero" in text
    assert "oldpage" not in text


def test_docs_publish_creates_docs_dir(
    pages_repo: PagesRepo, tmp_path: Path, stub_pagefind: None
) -> None:
    # A Pages branch without any docs/ yet (seeded with the www pages only).
    seed = pages_repo.tree()
    run_git(["rm", "-rq", "docs"], seed)
    run_git(["commit", "-q", "-m", "no docs yet"], seed)
    run_git(["push", "-q", "origin", f"HEAD:{PAGES_BRANCH}"], seed)
    build = docs_build(tmp_path, "v2.0.0", {"index.html": page("x")})
    result = docs(pages_repo, build)
    assert result.changed
    tree = pages_repo.tree()
    assert (tree / "docs/v2.0.0/index.html").is_file()
    assert (tree / "docs/stable").readlink() == Path("v2.0.0")


def test_publish_message_callable(
    pages_repo: PagesRepo, stub_pagefind: None
) -> None:
    # The message may depend on what the stage did (recomputed per attempt).
    seen: list[str] = []

    def stage(root: Path) -> None:
        write(root / "note.txt", "x\n")
        seen.append("staged")

    result = publish(
        pages_repo.checkout,
        stage,
        lambda: f"n={len(seen)}",
    )
    assert result.changed and pages_repo.message() == "n=1"


def test_publish_pushes_to_the_checked_out_branch(
    pages_repo: PagesRepo, tmp_path: Path
) -> None:
    # The branch is whatever the checkout has: no argument names it.
    other = tmp_path / "other"
    run_git(
        ["clone", "-q", "-b", PAGES_BRANCH, str(pages_repo.bare), str(other)],
        tmp_path,
    )
    run_git(["checkout", "-q", "-b", "other-branch"], other)
    run_git(["push", "-q", "-u", "origin", "other-branch"], other)

    def stage(root: Path) -> None:
        write(root / "note.txt", "x\n")

    result = publish(other, stage, "on other")
    assert result.changed
    assert (
        run_git(["rev-parse", "other-branch"], pages_repo.bare).strip()
        == result.pages_sha
    )
    assert (
        run_git(
            ["log", "-1", "--format=%s", "other-branch"], pages_repo.bare
        ).strip()
        == "on other"
    )
    assert pages_repo.message() == "seed"  # gh-pages-new untouched


# -- the V+V report: publish vv ---------------------------------------------


def vv_build(tmp: Path, version: str, files: dict[str, str]) -> Path:
    """A build-website output with ``vv/<version>/`` holding ``files``.

    The build also holds www pages and a docs version, which ``publish vv``
    must not publish.

    Args:
        tmp: Parent directory.
        version: The report version directory name.
        files: Relative path to content, under ``vv/<version>/``.

    Returns:
        The build directory.
    """
    build = tmp / "vv-build"
    write(build / "index.html", page("buildsite"))
    write(build / "docs" / version / "index.html", page("builddocs"))
    for rel, content in files.items():
        write(build / "vv" / version / rel, content)
    return build


def test_vv_redirect_mirrors_the_docs_redirect() -> None:
    assert redirect_html("docs") == REDIRECT_HTML
    assert redirect_html("vv") == REDIRECT_HTML.replace("/docs/", "/vv/")


def test_vv_publish(
    pages_repo: PagesRepo, tmp_path: Path, stub_pagefind: None
) -> None:
    docs(pages_repo, docs_build(tmp_path, "v2.0.0", {"index.html": page("d")}))
    before = pages_repo.tree()
    build = vv_build(
        tmp_path,
        "v2.0.0",
        {"index.html": page("report"), "rimea/rimea-1.html": page("row")},
    )
    result = publish_vv(build, "v2.0.0", pages_repo.checkout, SOURCE_SHA)
    assert result.changed and result.pages_sha == pages_repo.tip()
    assert pages_repo.message() == "vv: publish v2.0.0 (abcdef123)"
    tree = pages_repo.tree()
    assert (tree / "vv/v2.0.0/rimea/rimea-1.html").read_text() == page("row")
    assert (tree / "vv/stable").readlink() == Path("v2.0.0")
    content = json.loads((tree / "vv/versions.json").read_text())
    assert [e["name"] for e in content] == ["stable", "v2.0.0"]
    assert content[0]["url"] == "https://www.jupedsim.org/vv/stable/"
    redirect = (tree / "vv/index.html").read_text()
    assert (
        'location.replace("/vv/stable/" + location.search + location.hash)'
        in redirect
    )
    assert 'content="0; url=/vv/stable/"' in redirect
    assert (tree / "pagefind/stub.txt").is_file()
    # docs/ and the www pages are untouched; the build's www pages and docs
    # are not published by vv.
    assert snapshot(tree / "docs") == snapshot(before / "docs")
    assert (tree / "docs/stable").readlink() == Path("v2.0.0")
    for kept in ("CNAME", ".nojekyll", "old.html"):
        assert (tree / kept).read_bytes() == (before / kept).read_bytes()
    assert not (tree / "index.html").exists()
    changed = run_git(
        ["diff", "--name-only", "HEAD~1", "HEAD"], tree
    ).splitlines()
    assert changed and all(
        p.startswith(("vv/", "pagefind/")) for p in changed
    ), changed


def test_vv_refuses_bad_input(
    pages_repo: PagesRepo, tmp_path: Path, stub_pagefind: None
) -> None:
    build = vv_build(tmp_path, "v2.0.0", {"index.html": page("x")})
    tip = pages_repo.tip()
    with pytest.raises(UsageError, match="vX.Y.Z"):
        publish_vv(build, "2.0.0", pages_repo.checkout, SOURCE_SHA)
    with pytest.raises(UsageError, match="source sha"):
        publish_vv(build, "v2.0.0", pages_repo.checkout, "master")
    with pytest.raises(UsageError, match="vv/v2.0.1/index.html"):
        publish_vv(build, "v2.0.1", pages_repo.checkout, SOURCE_SHA)
    # A docs-only build is not a report build.
    only_docs = docs_build(tmp_path, "v2.0.0", {"index.html": page("x")})
    with pytest.raises(UsageError, match="vv/v2.0.0/index.html"):
        publish_vv(only_docs, "v2.0.0", pages_repo.checkout, SOURCE_SHA)
    assert pages_repo.tip() == tip


def test_vv_replaces_existing_version_dir(
    pages_repo: PagesRepo, tmp_path: Path, stub_pagefind: None
) -> None:
    first = vv_build(
        tmp_path / "a",
        "v2.0.0",
        {"index.html": page("x"), "stale.html": page("stale")},
    )
    publish_vv(first, "v2.0.0", pages_repo.checkout, SOURCE_SHA)
    second = vv_build(tmp_path / "b", "v2.0.0", {"index.html": page("y")})
    publish_vv(second, "v2.0.0", pages_repo.checkout, SOURCE_SHA)
    tree = pages_repo.tree()
    assert not (tree / "vv/v2.0.0/stale.html").exists()
    assert (tree / "vv/v2.0.0/index.html").read_text() == page("y")
    # A second release moves stable; the first stays published.
    third = vv_build(tmp_path / "c", "v2.1.0", {"index.html": page("z")})
    publish_vv(third, "v2.1.0", pages_repo.checkout, SOURCE_SHA)
    tree = pages_repo.tree()
    assert (tree / "vv/stable").readlink() == Path("v2.1.0")
    assert (tree / "vv/v2.0.0/index.html").is_file()
    names = [
        e["name"] for e in json.loads((tree / "vv/versions.json").read_text())
    ]
    assert names == ["stable", "v2.1.0", "v2.0.0"]


def test_www_and_docs_publish_keep_vv(
    pages_repo: PagesRepo, tmp_path: Path, stub_pagefind: None
) -> None:
    publish_vv(
        vv_build(tmp_path, "v2.0.0", {"index.html": page("r")}),
        "v2.0.0",
        pages_repo.checkout,
        SOURCE_SHA,
    )
    before = pages_repo.tree()
    publish_www(
        www_build(tmp_path, {"index.html": page("home")}),
        pages_repo.checkout,
        SOURCE_SHA,
    )
    docs(pages_repo, docs_build(tmp_path, "v2.0.0", {"index.html": page("d")}))
    tree = pages_repo.tree()
    assert snapshot(tree / "vv") == snapshot(before / "vv")
    assert (tree / "vv/stable").readlink() == Path("v2.0.0")
    assert "/vv" in WWW_EXCLUDES


def test_cli_publish_vv(
    pages_repo: PagesRepo,
    tmp_path: Path,
    stub_pagefind: None,
    capsys: pytest.CaptureFixture[str],
) -> None:
    build = vv_build(tmp_path, "v2.0.0", {"index.html": page("r")})
    args = [
        "publish",
        "vv",
        "--build",
        str(build),
        "--version",
        "v2.0.0",
        "--checkout",
        str(pages_repo.checkout),
        "--source-sha",
        SOURCE_SHA,
    ]
    assert main(args) == 0
    tip = pages_repo.tip()
    assert f"pages_sha={tip}\nchanged=true\n" in capsys.readouterr().out
    assert main(args) == 0
    assert f"pages_sha={tip}\nchanged=false\n" in capsys.readouterr().out
    assert main(args[:2] + args[4:]) == 2  # --build is required
    without_version = [a for a in args if a not in ("--version", "v2.0.0")]
    assert main(without_version) == 2


def test_publish_vv_real_pagefind(
    pages_repo: PagesRepo, tmp_path: Path
) -> None:
    # The real indexer: vv/stable (the published report) is indexed next to
    # the docs; versioned report directories are not.
    from tests.test_pagefind import fragments

    docs(
        pages_repo,
        docs_build(tmp_path, "v2.0.0", {"index.html": page("pptwozero")}),
    )
    publish_vv(
        vv_build(tmp_path, "v2.0.0", {"index.html": page("ppreport")}),
        "v2.0.0",
        pages_repo.checkout,
        SOURCE_SHA,
    )
    found = fragments(pages_repo.tree() / "pagefind")
    assert [c for u, c in found if u == "/vv/stable/"] == ["ppreport."]
    assert [c for u, c in found if u == "/docs/stable/"] == ["pptwozero."]
    assert not any(u.startswith("/vv/v2") for u, _ in found)
