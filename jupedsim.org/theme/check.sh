#!/usr/bin/env bash
# SPDX-License-Identifier: LGPL-3.0-or-later
#
# check.sh — build the jupedsim_book fixture (site and docs mode) plus the
# real jupedsim.org/www and jupedsim.org/docs projects, then assert the
# theme's markup contract. The V+V report (jupedsim.org/vv) is not rebuilt
# here: when <build-dir>/website/vv/v<jupedsim version>/ exists (ninja
# website-vv or website-vv-fast), that output is checked.
# Prints one ok/FAIL line per assertion and ends with CHECK PASSED (exit 0)
# or CHECK FAILED (exit 1).
#
#   bash jupedsim.org/theme/check.sh [--build-dir <path>] [--keep <dir>]
#
# --build-dir  build directory whose `environment` is sourced
#              (default: <worktree>/../<worktree basename>-build)
# --keep <dir> write outputs to <dir> (wiped first) and keep them;
#              default is a temp dir removed on exit. <dir> must be new,
#              empty or an earlier --keep dir, and not inside the checkout.
# (For the main clone `jupedsim/` the build dir is `build/`: pass --build-dir.)
set -euo pipefail

theme_dir="$(cd "$(dirname "$0")" && pwd)"
repo="$(cd "$theme_dir/../.." && pwd)"
fixture="$theme_dir/tests/fixture"
org="$repo/jupedsim.org"

build_dir="$(dirname "$repo")/$(basename "$repo")-build"
keep=""
while [ $# -gt 0 ]; do
    case "$1" in
    --build-dir)
        build_dir="${2:?--build-dir needs a path}"
        shift 2
        ;;
    --keep)
        keep="${2:?--keep needs a directory}"
        shift 2
        ;;
    -h | --help)
        sed -n '4,17p' "$0"
        exit 0
        ;;
    *)
        echo "unknown argument: $1" >&2
        exit 2
        ;;
    esac
done

if [ ! -f "$build_dir/environment" ]; then
    echo "error: $build_dir/environment not found; configure the build dir or pass --build-dir" >&2
    exit 2
fi
# shellcheck disable=SC1091
source "$build_dir/environment"

marker=".jupedsim-book-check"
if [ -n "$keep" ]; then
    # Guard the wipe: only an earlier --keep dir (marker file) or an empty dir,
    # never /, $HOME, the checkout or anything inside it.
    real() { python -c 'import os, sys; print(os.path.realpath(sys.argv[1]))' "$1"; }
    k="$(real "$keep")"
    r="$(real "$repo")"
    case "$k/" in
    / | "$(real "$HOME")/" | "$r"/*)
        echo "error: refusing --keep $keep (resolves to $k)" >&2
        exit 2
        ;;
    esac
    case "$r/" in "$k"/*)
        echo "error: refusing --keep $keep (contains the checkout)" >&2
        exit 2
        ;;
    esac
    if [ -e "$k" ] && [ ! -f "$k/$marker" ] && [ -n "$(ls -A "$k" 2>/dev/null)" ]; then
        echo "error: refusing to wipe non-empty $k (not an earlier --keep dir)" >&2
        exit 2
    fi
    rm -rf "$k"
    mkdir -p "$k"
    touch "$k/$marker"
    out="$k"
else
    out="$(mktemp -d "${TMPDIR:-/tmp}/jupedsim-book-check.XXXXXX")"
    trap 'rm -rf "$out"' EXIT
fi

fail=0
pass=0

# build NAME SPHINX-ARGS... — run sphinx-build into $out/NAME;
# a non-zero exit is a failure, warnings print the log.
build() {
    local name="$1" log="$out/$1.log"
    shift
    echo "== build $name"
    if ! python -m sphinx "$@" "$out/$name" >"$log" 2>&1; then
        echo "FAIL: build $name failed (log: $log)"
        cat "$log"
        fail=$((fail + 1))
        return 0
    fi
    if grep -qE ': (WARNING|ERROR|CRITICAL):' "$log"; then
        echo "note: build $name emitted warnings:"
        grep -E ': (WARNING|ERROR|CRITICAL):' "$log"
    fi
    echo "ok:   build $name"
    pass=$((pass + 1))
}

build fixture-site -T -W --keep-going -E -b html "$fixture"
FIXTURE_MODE=docs build fixture-docs -T -W --keep-going -E -b html "$fixture"
# nav_section=docs: the docs tree (and its 404 rule) is rendered only on docs pages.
FIXTURE_MODE=site-no-notfound build fixture-plain -T -W --keep-going -E -b html \
    -D html_theme_options.logo_dark= -D html_theme_options.nav_section=docs "$fixture"
# bad-template.md (template: nope) is only part of this build; without -W,
# its one warning is asserted below.
# It also drops the logo (logo_light empty): the brand falls back to the site name.
FIXTURE_MODE=bad-template build fixture-badtpl -T --keep-going -E -b html \
    -D html_theme_options.logo_light= -D html_theme_options.logo_dark= "$fixture"
# List options are Python objects from conf.py; a string (here via -D) is
# ignored with one warning instead of being parsed. html_css_files: a project
# stylesheet must load after the theme's (ordering asserted below).
build fixture-strnav -T --keep-going -E -b html \
    -D 'html_theme_options.nav_items=[{"title":"X","url":"/x/"}]' \
    -D html_css_files=project.css "$fixture"
# Build info (nightly site): JUPEDSIM_BUILD_INFO adds a strip above the bar.
# The label carries markup to check escaping.
bi_sha=0123456789abcdef0123456789abcdef01234567
bi_json="{\"label\": \"Nightly <build> of master\", \"sha\": \"$bi_sha\", \"url\": \"https://github.com/PedestrianDynamics/jupedsim/commit/$bi_sha\", \"built_at\": \"2026-12-08T01:12:00Z\", \"run_url\": \"https://github.com/PedestrianDynamics/jupedsim/actions/runs/1\"}"
JUPEDSIM_BUILD_INFO="$bi_json" build fixture-buildinfo -T -W --keep-going -E -b html "$fixture"
if [ -f "$org/www/conf.py" ]; then
    build www -T -W --keep-going -E -b html "$org/www"
    have_www=1
else
    echo "SKIP: build www (jupedsim.org/www/conf.py does not exist yet)"
    have_www=0
fi
build docs -T -W --keep-going -E -b html -D nb_execution_mode=off "$org/docs"

# Assertions never abort the script (set -e is off from here on).
set +e

ok() {
    echo "ok:   $1"
    pass=$((pass + 1))
}
bad() {
    echo "FAIL: $1"
    fail=$((fail + 1))
}
# count FILE PATTERN(ERE) MIN LABEL
count() {
    local file="$1" pat="$2" min="$3" label="$4" n rc
    if [ ! -f "$file" ]; then
        bad "$label (missing $file)"
        return
    fi
    n=$(grep -oE -- "$pat" "$file" | wc -l | tr -d ' ')
    rc=$?  # pipefail: grep's status (1 = no match, 2 = error)
    if [ "$rc" -gt 1 ]; then
        bad "$label (grep error)"
        return
    fi
    if [ "$n" -lt "$min" ]; then bad "$label (found $n, want >= $min)"; else ok "$label ($n)"; fi
}
# none FILE PATTERN(ERE) LABEL — must not match in that one file
none() {
    local file="$1" pat="$2" label="$3" n rc
    if [ ! -f "$file" ]; then
        bad "$label (missing $file)"
        return
    fi
    n=$(grep -oE -- "$pat" "$file" | wc -l | tr -d ' ')
    rc=$?  # pipefail: grep's status (1 = no match, 2 = error)
    if [ "$rc" -gt 1 ]; then
        bad "$label (grep error)"
        return
    fi
    if [ "$n" -ne 0 ]; then bad "$label (found $n, want 0)"; else ok "$label"; fi
}
# absent DIR PATTERN(ERE) LABEL — must match no file below DIR
absent() {
    local dir="$1" pat="$2" label="$3" hits rc
    if [ ! -d "$dir" ]; then
        bad "$label (missing $dir)"
        return
    fi
    hits=$(grep -rEl -- "$pat" "$dir")
    rc=$?
    if [ "$rc" -gt 1 ]; then
        bad "$label (grep error)"
    elif [ -n "$hits" ]; then
        bad "$label:"
        echo "$hits" | sed 's/^/      /'
    else ok "$label"; fi
}
# exactly FILE PATTERN(ERE) N LABEL
exactly() {
    local file="$1" pat="$2" want="$3" label="$4" n rc
    if [ ! -f "$file" ]; then
        bad "$label (missing $file)"
        return
    fi
    n=$(grep -oE -- "$pat" "$file" | wc -l | tr -d ' ')
    rc=$?  # pipefail: grep's status (1 = no match, 2 = error)
    if [ "$rc" -gt 1 ]; then
        bad "$label (grep error)"
        return
    fi
    if [ "$n" -ne "$want" ]; then bad "$label (found $n, want $want)"; else ok "$label"; fi
}
# exists FILE LABEL
exists() {
    if [ -f "$1" ]; then ok "$2"; else bad "$2 (missing $1)"; fi
}
# before FILE ANCHOR A B LABEL — after the first ANCHOR (fixed string), A
# occurs before B; fails when any of the three is missing.
before() {
    local file="$1" anchor="$2" a="$3" b="$4" label="$5" res
    if [ ! -f "$file" ]; then
        bad "$label (missing $file)"
        return
    fi
    if res=$(python -c '
import sys
t = open(sys.argv[1], encoding="utf-8").read()
i = t.find(sys.argv[2])
if i < 0:
    print("anchor not found"); sys.exit(1)
t = t[i:]
pa, pb = t.find(sys.argv[3]), t.find(sys.argv[4])
print(f"{pa} vs {pb}")
sys.exit(0 if 0 <= pa < pb else 1)
' "$file" "$anchor" "$a" "$b"); then ok "$label ($res)"; else bad "$label ($res)"; fi
}

# block FILE START END NAME — copy the first START…END (fixed strings) of FILE
# to $out/blocks/NAME.html for count/none/exactly; fails when START is missing
# (the file is then absent, so later checks on it fail too).
mkdir -p "$out/blocks"
block() {
    local file="$1" start="$2" end="$3" name="$4"
    rm -f "$out/blocks/$name.html"
    if [ ! -f "$file" ]; then
        bad "block $name (missing $file)"
        return
    fi
    python -c '
import sys
t = open(sys.argv[1], encoding="utf-8").read()
i = t.find(sys.argv[2])
if i < 0:
    sys.exit(1)
j = t.find(sys.argv[3], i)
open(sys.argv[4], "w", encoding="utf-8").write(t[i : j + len(sys.argv[3])] if j >= 0 else t[i:])
' "$file" "$start" "$end" "$out/blocks/$name.html" || bad "block $name ($start not in $file)"
}

fs="$out/fixture-site"
fd="$out/fixture-docs"
page="$fs/articles/kitchen.html"

echo "== article ($page)"
count "$page" '<article class="report"' 1 "article.report shell"
count "$page" 'data-pagefind-body' 1 "pagefind body"
count "$page" 'data-pagefind-filter="section:Article"' 1 "pagefind section filter"
count "$page" '<p class="report-kicker">Article</p>' 1 "kicker = Article"
count "$page" '<div class="report-body"' 1 "div.report-body"
count "$page" '[0-9]+ words</span>' 1 "word count"
count "$page" '[0-9]+ min read' 1 "reading time"
count "$page" 'data-lang="python"' 1 "data-lang=python"
count "$page" 'data-lang="cpp"' 1 "data-lang=cpp"
count "$page" 'class="(highlight-default|literal-block)[^"]*"' 1 "bare literal block"
none "$page" '(highlight-default|literal-block)[^>]*data-lang' "bare literal block has no data-lang"
count "$page" 'highlight-bash notranslate"[^>]*(id="named-block"[^>]*data-lang="bash"|data-lang="bash"[^>]*id="named-block")' 1 "named code block has data-lang"
none "$page" 'highlight-(text|none) [^>]*data-lang' "text/none blocks have no data-lang"
count "$page" '<span class="k">' 1 "pygments token classes"
count "$page" '<span id="kitchen"></span><h1' 1 "labelled page title (h1 not first child)"
count "$page" 'class="doctest highlight-default notranslate"' 1 "doctest block (class before highlight-*)"
count "$page" 'admonition warning' 1 "warning admonition"
count "$page" 'footnote-reference' 1 "footnote reference"
count "$page" 'class="math notranslate' 2 "math (inline + display)"
count "$page" '<figcaption>' 1 "figcaption"
count "$page" '<aside class="book-menu"' 1 "sidebar"
count "$page" '<nav class="book-pagenav"' 1 "prev/next nav"
count "$page" 'class="book-pagenav-next" href="[^"]+" rel="next"' 1 "pagenav rel=next link"
count "$page" 'id="TableOfContents"' 1 "toc rendered"
count "$page" "localStorage\.getItem\('theme'\)" 1 "no-flash head snippet"
count "$page" 'id="menu-control"' 1 "mobile menu checkbox"
count "$page" 'id="toc-control"' 1 "mobile toc checkbox"
count "$page" '<link rel="canonical" href="https://example\.org/articles/kitchen\.html"' 1 "canonical url"

echo "== notes"
notes="$fs/notes/index.html"
count "$notes" 'class="post-list"' 1 "notes post-list"
exactly "$notes" 'class="post-list-item' 2 "notes list has 2 entries"
before "$notes" 'class="post-list"' '2026-01-02' '2025-12-31' "notes list newest first"
exactly "$notes" '<p class="post-list-desc">' 2 "notes list description class = post-list-desc"
exactly "$notes" '^<a class="post-list-title" href="[^"]+">' 2 "notes list title <a> directly in <li>"
none "$notes" '<p><a [^>]*post-list-title' "notes list title not wrapped in <p>"
# :style: rows / rows-desc: each row is one link (date · title · →), the
# description only in rows-desc; the default style above is unchanged.
count "$notes" 'class="post-rows"' 1 "notes rows list (ul.post-rows)"
block "$notes" 'limit-probe' '</ul>' notes-limit
exactly "$out/blocks/notes-limit.html" 'class="post-row"' 1 "rows :limit: 1 has exactly 1 row"
exactly "$out/blocks/notes-limit.html" '<li class="post-row"><a class="post-row-link" href="2026-01-02-second.html">' 1 "row = one link to the newest note"
count "$out/blocks/notes-limit.html" '<time class="post-row-date" datetime="2026-01-02">2026-01-02</time>' 1 "row date as <time datetime>"
count "$out/blocks/notes-limit.html" '<span class="post-row-title">Second note</span>' 1 "row title"
count "$out/blocks/notes-limit.html" '<span class="post-row-arrow" aria-hidden="true">→</span></a></li>' 1 "row arrow aria-hidden, last in the link"
none "$out/blocks/notes-limit.html" 'post-row-desc' "rows style has no description"
block "$notes" 'desc-probe' '</ul>' notes-desc
exactly "$out/blocks/notes-desc.html" 'class="post-row"' 2 "rows-desc lists both notes"
before "$out/blocks/notes-desc.html" 'post-rows' '2026-01-02' '2025-12-31' "rows-desc newest first"
exactly "$out/blocks/notes-desc.html" '<span class="post-row-desc">[^<]+</span></a></li>' 2 "rows-desc: description last in the link"
count "$out/blocks/notes-desc.html" '<span class="post-row-title">First note: A &amp; B</span>' 1 "row title escaped"
count "$out/blocks/notes-desc.html" '<span class="post-row-desc">The first note, written on new year&#x27;s eve &amp; &lt;after&gt;.</span>' 1 "row description escaped"
note="$fs/notes/2026-01-02-second.html"
count "$note" '<p class="report-kicker">Note</p>' 1 "kicker = Note"
# Section listing pages (notes/index): no default kicker, the description as
# subtitle, and no prev/next (it would repeat the first row of the list).
lst="$fs/notes/index.html"
exactly "$lst" 'class="report-kicker"' 0 "listing page: no kicker"
count "$lst" '<p class="report-subtitle">News about releases and the project\.</p>' 1 "listing page: description subtitle"
exactly "$lst" 'book-pagenav' 0 "listing page: no prev/next"
exactly "$lst" 'data-pagefind-filter="section:"' 0 "listing page: no empty pagefind section filter"
none "$note" 'words</span>' "no word count on notes"
exactly "$note" '<time datetime="2026-01-02"' 1 "note header has <time datetime>"
none "$note" 'data-pagefind-meta="title:[^"]*, date:' "pagefind title does not swallow the date"
count "$note" '<time datetime="2026-01-02" data-pagefind-meta="date\[datetime\]"' 1 "pagefind date on <time>"
exactly "$fs/articles/htmlout.html" '>[0-9]{1,2} words</span>' 1 "raw HTML output not counted as words"
count "$fs/articles/kitchen-md.html" 'class="report-subtitle"' 1 "kitchen-md description as subtitle"
# Pagefind indexes only pages with data-pagefind-body (design: never search,
# genindex, 404, _modules or stubs).
none "$fs/search.html" 'data-pagefind-body' "search page not indexed"
none "$fs/genindex.html" 'data-pagefind-body' "genindex page not indexed"
none "$fs/404.html" 'data-pagefind-body' "404 page not indexed"
# Pagefind returns result URLs relative to the index's site root; search.js
# derives that root from the pagefind.js URL (production: "/", previews:
# /pull-requests/<N>/).
count "$theme_dir/jupedsim_book/static/search.js" 'baseUrl' 1 "search.js sets Pagefind's baseUrl from the pagefind.js URL"
count "$fs/search.html" 'class="report-header"' 1 "search page has report header"
count "$fs/genindex.html" 'class="report-header"' 1 "genindex page has report header"
none "$fs/articles/tiny.html" 'id="toc-control"' "no toc checkbox on page without sections"
feed="$fs/notes/feed.xml"
if [ ! -f "$feed" ]; then
    bad "feed.xml parses (missing $feed)"
elif python -c 'import sys, xml.etree.ElementTree as E; E.parse(sys.argv[1])' "$feed" 2>/dev/null; then
    ok "feed.xml parses"
else
    bad "feed.xml parses"
fi
exactly "$feed" '<item>' 2 "feed has 2 items"
before "$feed" '<item>' '2026-01-02' '2025-12-31' "feed newest first"

echo "== notebook, api, search"
tiny="$fs/articles/tiny.html"
count "$tiny" 'cell_input' 1 "notebook cell_input"
count "$tiny" 'cell_output' 1 "notebook cell_output"
count "$tiny" 'highlight-ipython3 notranslate"[^>]*data-lang="python"' 1 "ipython3 -> data-lang=python"
count "$tiny" '<pre><span></span>hello' 1 "notebook output text"
api="$fs/api/dummymod/index.html"
count "$api" 'sig sig-object py' 1 "autoapi signature"
count "$api" 'headerlink' 1 "headerlink"
count "$fs/search.html" 'searchtools\.js' 1 "search page loads searchtools.js"
count "$fs/search.html" 'name="q" aria-labelledby="search-documentation"' 1 "search page query input"
count "$fs/_static/pygments.css" '\.highlight \.k \{ color: #007020' 1 "friendly pygments style"
# Dark syntax colours: generated from Pygments github-dark at build time,
# scoped to the dark theme (data-theme and no-JS), screen only.
pd="$fs/_static/pygments-dark.css"
for d in "$fs" "$out/www" "$out/docs"; do
    exists "$d/_static/pygments-dark.css" "pygments-dark.css written (${d#"$out"/})"
done
count "$pd" '\[data-theme="dark"\] \.highlight \.kn \{ color: #FF7B72; font-weight: normal; font-style: normal; background-color: transparent; border: 0 \}' 1 "dark .kn: github-dark colour, light bold reset"
block "$pd" '[data-theme="dark"] .highlight .c {' '}' dark-comment
count "$out/blocks/dark-comment.html" 'font-style: italic' 1 "dark comment stays italic"
none "$out/blocks/dark-comment.html" 'font-style: normal' "dark comment: no italic reset"
if res=$(python - "$fs/_static/pygments.css" "$pd" <<'P2'
import re, sys
# .hll (emphasised lines) is the theme's own rule (content.css).
light = set(re.findall(r"^\.highlight \.([\w-]+) \{", open(sys.argv[1]).read(), re.M)) - {"hll"}
dark = open(sys.argv[2]).read()
miss = [c for c in sorted(light)
        for pre in ('[data-theme="dark"]', ":root:not([data-theme])")
        if f"{pre} .highlight .{c} {{" not in dark]
print(f"{len(light)} light classes; missing: {miss or '-'}")
sys.exit(bool(miss) or not light)
P2
); then ok "every light token class has both dark rules ($res)"
else bad "every light token class has both dark rules ($res)"; fi
if res=$(python - "$pd" <<'P2'
import re, sys
media, bad, n = None, [], 0
for i, line in enumerate(open(sys.argv[1], encoding="utf-8"), 1):
    if line.startswith("@media"):
        media = line
    elif line.startswith("}"):
        media = None
    elif ".highlight" in line:
        n += 1
        if not (media or "").startswith("@media screen"):
            bad.append(str(i))
print(f"{n} rules")
sys.exit(bool(bad) or n == 0)
P2
); then ok "pygments-dark.css rules screen-only ($res)"
else bad "pygments-dark.css rules screen-only ($res)"; fi
before "$page" '<head>' '_static/pygments.css' '_static/pygments-dark.css' "pygments-dark.css loads after pygments.css"
# Written before the pages, so its link gets Sphinx's ?v=<crc32> cache-buster.
crc=$(python -c 'import sys, zlib; print("%08x" % zlib.crc32(open(sys.argv[1], "rb").read().replace(b"\r", b"")))' "$pd" 2>/dev/null)
count "$page" "_static/pygments-dark\.css\?v=${crc:-none}\"" 1 "pygments-dark.css link carries its checksum (${crc:-none})"
# Emphasised lines (.hll) are the theme's: github-dark's grey #6e7681 leaves
# its tokens at 1.5-2.4:1 contrast. Every dark token rule resets what the
# light style may set (weight, style, background, border) unless it sets it.
none "$pd" '\.hll' "pygments-dark.css leaves .hll to the theme"
count "$fs/_static/content.css" '\.report-body \.highlight \.hll \{ background-color: light-dark\(#ffffcc, rgba\(255, 255, 0, 0\.12\)\); \}' 1 "theme .hll: pale yellow in both palettes"
if res=$(python - "$pd" <<'P2'
import re, sys
rules = re.findall(r"^\s*(\S.*?\.highlight \.[\w-]+) \{([^}]*)\}", open(sys.argv[1]).read(), re.M)
bad = [sel for sel, body in rules
       if not all(p + ":" in body for p in ("font-weight", "font-style", "background-color", "border"))]
print(f"{len(rules)} rules; incomplete: {bad[:5] or '-'}")
sys.exit(bool(bad) or not rules)
P2
); then ok "dark token rules reset weight/style/background/border ($res)"
else bad "dark token rules reset weight/style/background/border ($res)"; fi
count "$pd" '\[data-theme="dark"\] \.highlight \.gd \{ color: #FFA198; background-color: #490202;' 1 "dark .gd keeps its own background"
if [ ! -e "$fs/_static/chroma-dark.css" ]; then ok "chroma-dark.css gone"; else bad "chroma-dark.css gone"; fi
none "$page" 'chroma-dark' "page links no chroma-dark.css"

echo "== docs mode ($fd/index.html)"
count "$fd/index.html" 'book-version-switcher' 1 "version switcher"
count "$fd/index.html" 'data-match="v9\.9\.9"' 1 "switcher version match"
count "$fd/index.html" '<p class="report-kicker">Docs</p>' 1 "kicker = Docs"
none "$fd/index.html" 'book-section-title' "no docs section title (the bar names the section)"
count "$fd/articles/kitchen.html" 'toctree-l1 current' 1 "docs tree toctree-l1 current"
count "$fd/articles/kitchen.html" 'toctree-l2 current' 1 "docs tree toctree-l2 current"

echo "== 404 sidebar"
# notfound.extension rewrites the tree's links to absolute ones, so the tree stays.
count "$fd/404.html" 'toctree-l1' 1 "docs 404 keeps the tree"
count "$fd/404.html" '<li class="toctree-l1"><a class="reference internal" href="/articles/' 1 "docs 404 tree links absolute"
none "$fd/404.html" 'href="(\.\./)*articles/' "docs 404 has no relative tree links"
count "$fs/404.html" '<a class="bracket-label" href="/articles/"' 1 "site 404 has the bar nav with absolute /articles/"
none "$fs/404.html" 'toctree-l1' "site 404 has no tree"
# Without the extension the tree is skipped (docs mode: fixture-plain sets
# nav_section) and no empty li.book-tree is left.
count "$out/fixture-plain/index.html" 'toctree-l1' 1 "fixture-plain renders the docs tree"
none "$out/fixture-plain/404.html" 'toctree-l1' "404 without notfound has no tree"
none "$out/fixture-plain/404.html" 'class="book-tree"' "404 without notfound has no empty li.book-tree"
count "$out/fixture-plain/404.html" 'href="/docs/stable/"' 1 "404 without notfound keeps nav links"
count "$fs/_static/layout.css" 'li\.toctree-l1\.current > ul' 1 "sidebar expansion css"
count "$fs/_static/content.css" 'math\[display="block"\] \{ display: block math' 1 "block MathML layout css"
count "$fs/_static/tokens.css" '@media screen and \(min-width: 72rem\) \{ :root \{ --measure: 53rem; \} \}' 1 "wide-screen measure only inside min-width 72rem"
exactly "$fs/_static/tokens.css" '--measure:' 2 "tokens.css sets --measure twice (base + wide screens)"
cat "$fs"/_static/{tokens,content,layout,components}.css >"$out/blocks/theme-all.css" 2>/dev/null
exactly "$out/blocks/theme-all.css" '--measure:' 2 "--measure set nowhere but tokens.css"
count "$fs/_static/layout.css" 'grid-template-columns: var\(--book-menu-w\) minmax\(0, var\(--measure\)\) var\(--book-toc-w\);' 1 "centred three-column book on wide screens"

echo "== landing"
# template: landing -> landing.html: hero (kicker, title, lede, CTAs, figure)
# instead of the report header, body as sections, no TOC and no prev/next.
land="$fs/landing.html"
exactly "$land" 'class="hero"' 1 "landing: one section.hero"
exactly "$land" 'class="hero-figure"' 1 "landing: one figure.hero-figure"
exactly "$land" '<figcaption' 1 "landing: one figcaption"
count "$land" '<figcaption class="bracket-label">Fig\. 1 — Trajectories through a bottleneck</figcaption>' 1 "landing: figure caption text"
exactly "$land" 'class="hf-alert"' 1 "landing: one hf-alert agent"
count "$land" 'class="hf-traj"' 8 "landing: >= 8 hf-traj trajectories"
exactly "$land" '<svg [^>]*role="img"[^>]*aria-label="Simulated trajectories of pedestrians leaving a room through a bottleneck"' 1 "landing: figure svg role=img + aria-label"
exactly "$land" '<p class="bracket-label hero-kicker">\[Jülich Pedestrian Simulator\]</p>' 1 "landing: hero kicker"
exactly "$land" '<h1 class="hero-title">Fixture landing</h1>' 1 "landing: hero title = page title"
exactly "$land" '<p class="hero-lede">A landing page for the fixture &amp; its checks\.</p>' 1 "landing: lede from description (escaped)"
exactly "$land" 'class="btn btn-solid"' 1 "landing: one solid button"
exactly "$land" '<a class="btn btn-solid" href="/docs/stable/">Get started →</a>' 1 "landing: primary CTA -> /docs/stable/"
exactly "$land" '<a class="btn" href="https://github\.com/PedestrianDynamics/jupedsim">GitHub</a>' 1 "landing: secondary CTA (outlined)"
exactly "$land" '<a class="btn btn-icon" href="https://github\.com/PedestrianDynamics/jupedsim" aria-label="GitHub" title="GitHub"><svg ' 1 "landing: GitHub icon button after the CTAs"
exactly "$land" 'id="toc-control"' 0 "landing: no toc checkbox"
exactly "$land" 'class="book-toc"' 0 "landing: no toc"
exactly "$land" 'book-pagenav' 0 "landing: no prev/next"
exactly "$land" 'class="report-header"' 0 "landing: no report header"
exactly "$land" '<main class="book book--no-tree book--landing">' 1 "landing: main.book--landing"
count "$land" 'class="post-rows"' 1 "landing: notes-list rows"
exactly "$land" '<div class="rows docutils container">' 1 "landing: rows container"
exactly "$land" '<div class="report-body landing-body" data-pagefind-body>' 1 "landing: body indexed by Pagefind"
exactly "$land" '<div class="hero-text" data-pagefind-body>' 1 "landing: hero text (lede) indexed by Pagefind"
# The fixture landing page has no toc key: template: landing alone drops the TOC.
none "$fixture/landing.md" '^toc:' "landing fixture has no toc key"
# basic.css pads <figure>; the hero figure fills its grid cell.
count "$fs/_static/components.css" '^\.hero-figure \{ margin: 0; padding: 0; \}' 1 "hero figure: no basic.css margin/padding"
exactly "$land" 'data-pagefind-meta="title:Fixture landing"' 1 "landing: Pagefind title"
count "$land" '<title>Fixture landing' 1 "landing: <title> = page title"
before "$land" '<section class="hero">' 'class="hero-text"' 'class="hero-figure"' "landing: hero text before the figure"
before "$land" '<article class="landing"' '</section>' 'class="report-body landing-body"' "landing: body after the hero"
exactly "$page" '<main class="book book--no-tree">' 1 "article: no book--landing"
none "$page" 'class="hero' "article: no hero"
# hero_kicker / hero_caption come from front matter; without them the hero
# has neither (landing-bare.md), and the theme template holds no site text.
bare="$fs/landing-bare.html"
exactly "$bare" 'class="hero-figure"' 1 "bare landing: figure"
none "$bare" 'hero-kicker' "bare landing: no kicker without hero_kicker"
none "$bare" '<figcaption' "bare landing: no figcaption without hero_caption"
none "$theme_dir/jupedsim_book/landing.html" 'Jülich Pedestrian Simulator|Trajectories through a bottleneck' "landing.html holds no site text"
for f in "$theme_dir"/jupedsim_book/*.html; do
    none "$f" 'Hugo' "no Hugo reference in ${f##*/}"
done
# Unknown template value: one warning naming page and value, default page.
bt="$out/fixture-badtpl.log"
exactly "$bt" ': (WARNING|ERROR|CRITICAL):' 1 "bad template: exactly one warning"
exactly "$bt" 'bad-template[^ ]*: WARNING: .*nope' 1 "bad template: warning names page and value"
count "$out/fixture-badtpl/bad-template.html" '<article class="report"' 1 "bad template: default page template"
none "$out/fixture-badtpl/bad-template.html" 'class="hero|book--landing' "bad template: no landing markup"
exactly "$out/fixture-badtpl/index.html" '<span class="book-brand-title">JuPedSim</span>' 1 "no logo: brand shows the site name"
none "$out/fixture-badtpl/index.html" 'class="book-logo' "no logo: no <img>"
count "$fs/articles/kitchen.html" 'class="versionchanged"' 1 "versionchanged directive"
count "$fs/articles/kitchen.html" 'class="versionremoved"' 1 "versionremoved directive"
count "$fs/articles/tiny.html" 'output stderr' 1 "notebook stderr output"
# CTA parsing: "Label|url"; missing | / empty label or url -> skipped + warning.
if res=$(cd "$theme_dir" && python - 2>&1 <<'P'
import sys
import jupedsim_book as jb
ok = [{"label": "Go", "url": "/docs/stable/"}, {"label": "B", "url": "https://x.org/a|b"}]
cases = [
    ({"cta_primary": " Go | /docs/stable/ ", "cta_secondary": "B|https://x.org/a|b"}, ok),
    ({"cta_primary": "Go|/docs/stable/", "cta_secondary": "no pipe"}, ok[:1]),
    ({"cta_primary": "Go|", "cta_secondary": "|/x"}, []),
    ({"cta_secondary": "Go|/docs/stable/"}, ok[:1]),
    ({}, []),
]
bad = [(m, jb._page_ctas(m, "p")) for m, want in cases if jb._page_ctas(m, "p") != want]
print(bad or "all cases")
sys.exit(bool(bad))
P
); then ok "CTA parsing ($(echo "$res" | tail -1))"
else bad "CTA parsing ($res)"; fi
# Theme options: Python lists/dicts only; strings (JSON or literal) are not
# parsed. _as_list still splits a comma string (theme.conf defaults).
if res=$(cd "$theme_dir" && python - 2>&1 <<'P2'
import sys
import jupedsim_book as jb
A = {"title": "A", "url": "/a/", "external": False}
cases = [
    (jb._nav_items([{"title": " A ", "url": "/a/", "external": "yes"}]),
     [{"title": "A", "url": "/a/", "external": True}]),
    (jb._nav_items({"title": "A", "url": "/a/"}), [A]),
    (jb._nav_items(None), []),
    (jb._nav_items(""), []),
    (jb._nav_items('[{"title": "A", "url": "/a/"}]'), []),
    (jb._nav_items([("A", "/a/")]), []),
    (jb._as_dict('{"a/": "A"}', "kicker_by_prefix"), {}),
    (jb._as_dict({"a/": 1}, "kicker_by_prefix"), {"a/": "1"}),
    (jb._as_dict(None, "kicker_by_prefix"), {}),
    (jb._as_list("a/, b/"), ["a/", "b/"]),
    (jb._as_list(["a/"]), ["a/"]),
    (jb._as_list(""), []),
]
bad = [(i, got, want) for i, (got, want) in enumerate(cases) if got != want]
print(bad or "all cases")
sys.exit(bool(bad))
P2
); then ok "theme option parsing ($(echo "$res" | tail -1))"
else bad "theme option parsing ($res)"; fi
sn="$out/fixture-strnav.log"
exactly "$sn" 'WARNING: jupedsim_book: nav_items must be a list' 1 "string nav_items: one warning"
none "$out/fixture-strnav/index.html" 'href="/x/"' "string nav_items: not parsed into links"
# Theme CSS sits between extension CSS (priority 500) and the project's
# html_css_files (800): it restyles the former, the latter overrides it.
sp="$out/fixture-strnav/index.html"
before "$sp" '<head>' '_static/copybutton.css' '_static/tokens.css' "theme css loads after extension css"
before "$sp" '<head>' '_static/pygments-dark.css' '_static/project.css' "project html_css_files load after the theme css"
exists "$theme_dir/jupedsim_book/hero-figure.svg" "hero-figure.svg in the theme"
hf_size=$(wc -c <"$theme_dir/jupedsim_book/hero-figure.svg" 2>/dev/null | tr -d ' ')
if [ -n "$hf_size" ] && [ "$hf_size" -le 15360 ]; then ok "hero-figure.svg <= 15360 bytes ($hf_size)"
else bad "hero-figure.svg <= 15360 bytes (${hf_size:-missing})"; fi
none "$theme_dir/jupedsim_book/hero-figure.svg" '(fill|stroke)="#|style=' "hero-figure.svg: colours only via classes"
exactly "$fs/_static/tokens.css" '--alert: light-dark\(#c22f1f, #e04b30\)' 1 "--alert token (light, dark)"

echo "== top bar"
# One bar per page; brand, search and theme toggle only in the bar; the left
# track holds the version select + docs tree on docs pages and nothing but
# the drawer nav on site pages.
for p in "$fs/index.html" "$page" "$fs/notes/2026-01-02-second.html" "$fs/404.html" \
    "$fs/search.html" "$fd/index.html" "$fd/articles/kitchen.html" "$fd/404.html"; do
    l="${p#"$out"/}"
    exactly "$p" '<header class="site-bar">' 1 "one header.site-bar ($l)"
    exactly "$p" 'id="book-theme-toggle"' 1 "one theme toggle ($l)"
    exactly "$p" 'id="book-search-input"' 1 "one search input ($l)"
    exactly "$p" 'class="book-header' 0 "no old header.book-header ($l)"
    b="menu-$(echo "$l" | tr '/.' '__')"
    block "$p" '<aside class="book-menu"' '</aside>' "$b"
    none "$out/blocks/$b.html" 'book-brand|book-search|book-theme-toggle' "left track has no brand/search/toggle ($l)"
    count "$out/blocks/$b.html" '<nav class="site-nav-drawer" aria-label="Site \(menu\)">' 1 "drawer nav in the left track ($l)"
    case "$p" in
    "$fs"/*)
        exactly "$p" 'id="book-version-switcher"' 0 "no version select on site pages ($l)"
        none "$out/blocks/$b.html" 'toctree-l1' "no docs tree on site pages ($l)"
        exactly "$p" '<main class="book book--no-tree">' 1 "main.book--no-tree on site pages ($l)"
        ;;
    *)
        exactly "$p" 'id="book-version-switcher"' 1 "version select on docs pages ($l)"
        count "$out/blocks/$b.html" 'toctree-l1' 1 "docs tree on docs pages ($l)"
        exactly "$p" '<main class="book">' 1 "main.book with tree track on docs pages ($l)"
        ;;
    esac
done
# Four bracketed items; the page's section is aria-current (prefix on the
# site, nav_section on docs pages); the landing page has none.
nav_items='<a class="bracket-label" href="/articles/"( aria-current="page")?>\[Articles\]</a>|<a class="bracket-label" href="/notes/"( aria-current="page")?>\[Notes\]</a>|<a class="bracket-label" href="/docs/stable/"( aria-current="page")?>\[Docs\]</a>|<a class="bracket-label" href="/docs/v1x/v1\.4\.2/"( aria-current="page")?>\[Docs v1&nbsp;<span aria-hidden="true">↗</span>\]</a>'
check_nav() {  # check_nav FILE NAME ACTIVE-HREF-or-empty
    local p="$1" n="$2" act="$3" l="${1#"$out"/}"
    block "$p" '<nav class="site-nav" aria-label="Site">' '</nav>' "nav-$n"
    exactly "$out/blocks/nav-$n.html" "$nav_items" 4 "bar nav has the four items ($l)"
    if [ -n "$act" ]; then
        exactly "$out/blocks/nav-$n.html" 'aria-current="page"' 1 "bar nav: one active item ($l)"
        exactly "$out/blocks/nav-$n.html" "<a class=\"bracket-label\" href=\"$act\" aria-current=\"page\">" 1 "bar nav: $act active ($l)"
    else
        none "$out/blocks/nav-$n.html" 'aria-current' "bar nav: no active item ($l)"
    fi
}
check_nav "$fs/index.html" site-index ""
check_nav "$fs/landing.html" site-landing ""
check_nav "$page" site-kitchen /articles/
check_nav "$fs/notes/2026-01-02-second.html" site-note /notes/
check_nav "$fd/articles/kitchen.html" docs-kitchen /docs/stable/
check_nav "$fd/index.html" docs-index /docs/stable/
count "$page" '<a class="bracket-label" href="/docs/v1x/v1\.4\.2/">\[Docs v1&nbsp;<span aria-hidden="true">↗</span>\]</a>' 2 "Docs v1 -> /docs/v1x/v1.4.2/ with ↗ (bar + drawer)"
for f in tokens content layout components; do exists "$fs/_static/$f.css" "$f.css shipped"; done
for f in jupedsim-style book site sphinx; do
    if [ ! -e "$fs/_static/$f.css" ]; then ok "old $f.css gone"; else bad "old $f.css gone"; fi
done
none "$page" '_static/(jupedsim-style|book|site|sphinx)\.css' "page links no old stylesheet"
count "$fs/_static/layout.css" 'scroll-margin-top' 1 "layout.css sets scroll-margin-top"
count "$fs/_static/tokens.css" '--bar-h' 1 "tokens.css defines --bar-h"
before "$page" '<head>' '_static/tokens.css' '_static/content.css' "content.css loads after tokens.css"
before "$page" '<head>' '_static/content.css' '_static/layout.css' "layout.css loads after content.css"
before "$page" '<head>' '_static/layout.css' '_static/components.css' "components.css loads after layout.css"
exactly "$fs/_static/layout.css" 'grid-template-columns' 4 "layout.css: one grid rule per breakpoint state"
cat "$fs"/_static/{tokens,content,layout,components}.css >"$out/blocks/theme-all.css" 2>/dev/null
exactly "$out/blocks/theme-all.css" '^\.book-pagenav \{' 1 ".book-pagenav defined once"
exactly "$out/blocks/theme-all.css" '^\.report-body figure \{' 1 ".report-body figure defined once"
exactly "$out/blocks/theme-all.css" '^\.book-search-results \{' 1 ".book-search-results defined once"
for f in "$theme_dir/jupedsim_book/theme.conf" "$fixture/conf.py" "$org/www/conf.py" \
    "$org/docs/conf.py"; do
    none "$f" 'nav_before|nav_after|nav_title' "no nav_before/nav_after/nav_title in ${f#"$repo"/}"
done

echo "== footer"
# One grid-aligned footer after </main> on every page (404, search and
# genindex included); the old footer.book-footer inside .book-page is gone.
footer_text='<p class="site-footer-text">© JuPedSim contributors · LGPL-3.0</p>'
footer_links='<ul class="site-footer-links"><li><a href="https://github\.com/PedestrianDynamics/jupedsim">GitHub</a></li><li><a href="/notes/feed\.xml">RSS</a></li><li><a href="/docs/v1x/v1\.4\.2/">1\.x docs</a></li></ul>'
for p in "$fs/index.html" "$page" "$fs/notes/index.html" "$fs/404.html" "$fs/search.html" \
    "$fs/genindex.html" "$fd/index.html" "$fd/articles/kitchen.html" "$fd/404.html" \
    "$fd/search.html" "$fd/genindex.html" "$out/fixture-plain/404.html"; do
    l="${p#"$out"/}"
    exactly "$p" '<footer class="site-footer">' 1 "one footer.site-footer ($l)"
    exactly "$p" 'class="book-footer"' 0 "no footer.book-footer ($l)"
    before "$p" '<main class="book' '</main>' '<footer class="site-footer">' "footer after </main> ($l)"
    b="footer-$(echo "$l" | tr '/.' '__')"
    block "$p" '<footer class="site-footer">' '</footer>' "$b"
    count "$out/blocks/$b.html" '<div class="site-footer-inner">' 1 "footer inner box ($l)"
    exactly "$out/blocks/$b.html" "$footer_text" 1 "footer text ($l)"
    exactly "$out/blocks/$b.html" "$footer_links" 1 "footer links GitHub · RSS · 1.x docs ($l)"
    count "$out/blocks/$b.html" 'href="/docs/v1x/v1\.4\.2/"' 1 "footer links the 1.x docs ($l)"
done
count "$fs/_static/layout.css" '\.site-footer' 1 "layout.css styles the footer"
# Short pages: body is a column and main takes the leftover height, so the
# footer ends the screen instead of starting below it (smoke: footer-in-view).
count "$fs/_static/layout.css" '^body \{ display: flex; flex-direction: column; min-height: 100vh; \}' 1 "body is a full-height column"
count "$fs/_static/layout.css" '^\.book \{ display: grid; grid-template-columns: minmax\(0, 1fr\); flex: 1 0 auto; \}' 1 "main takes the leftover height"
none "$fs/_static/layout.css" 'book-(menu|toc) \{[^}]* height: calc\(100vh' "sticky columns cap their height (max-height), they do not set it"

echo "== colour restraint"
# The accent is kept for running-text links, focus, the bar's active item
# and the current tree item: no shipped rule for kickers, TOC, tree links,
# version select, post lists, rows, buttons, footer or page nav uses it
# (focus rings and a.current excepted).
if res=$(python - "$fs/_static" <<'P'
import pathlib, re, sys
targets = (".report-kicker", "#TableOfContents", ".book-tree a", ".book-version-switcher",
           ".post-list", ".post-row", ".rows ", ".btn", ".site-footer", ".book-pagenav")
seen, hits = set(), []
for css in sorted(pathlib.Path(sys.argv[1]).glob("*.css")):
    for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css.read_text(encoding="utf-8")):
        for s in (x.strip() for x in re.split(r",(?![^()]*\))", sel)):
            t = next((t for t in targets if t in s + " "), None)
            if t is None or "focus" in s or "a.current" in s:
                continue
            seen.add(t)
            if "accent" in body:
                hits.append(f"{css.name}: {s}")
missing = [t for t in targets if t not in seen]
print("; ".join(hits) or "none", "| no rule for:", missing or "-")
sys.exit(bool(hits or missing))
P
); then ok "no accent in kicker/TOC/tree/select/list/row/button/footer/pagenav rules ($res)"
else bad "no accent in kicker/TOC/tree/select/list/row/button/footer/pagenav rules ($res)"; fi
block "$fs/_static/content.css" '.report-kicker {' '}' kicker-rule
count "$out/blocks/kicker-rule.html" 'color: var\(--ink-soft\);' 1 ".report-kicker is ink-soft"
none "$out/blocks/kicker-rule.html" 'accent' ".report-kicker rule has no accent"

echo "== colour tokens"
# Every dark colour is written once, as the second value of a light-dark()
# token in tokens.css; color-scheme (OS, data-theme, print) picks the value,
# so no stylesheet repeats the palette for the no-JS case.
if res=$(python - "$fs/_static" <<'P2'
import pathlib, re, sys
d = pathlib.Path(sys.argv[1])
text = "".join((d / f"{n}.css").read_text(encoding="utf-8").lower()
               for n in ("tokens", "content", "layout", "components"))
bad = []
for h in ("111318", "e6e8ec", "a9afb8", "878e97", "2a2e36", "1b1e25", "8b90ff",
          "a5a9ff", "6b93ff", "4cbf86", "a98bf0", "e0a030", "ef6a6a", "e04b30"):
    n = text.count("#" + h)
    inside = len(re.findall(r"light-dark\([^;]*#" + h, text))
    if n != 1 or inside != 1:
        bad.append(f"#{h}: {n}x, {inside}x in light-dark()")
print("; ".join(bad) or "each once, in light-dark()")
sys.exit(bool(bad))
P2
); then ok "dark palette defined once ($res)"
else bad "dark palette defined once ($res)"; fi
for f in tokens content components; do
    none "$fs/_static/$f.css" 'prefers-color-scheme' "no prefers-color-scheme in $f.css"
done
# tokens.css holds exactly one: :root[data-theme="dark"] { color-scheme: dark; }.
exactly "$fs/_static/tokens.css" 'data-theme="dark"' 1 "tokens.css: data-theme=dark only sets color-scheme"
for f in content components; do
    none "$fs/_static/$f.css" 'data-theme="dark"' "no data-theme=dark rule in $f.css"
done
exactly "$fs/_static/tokens.css" 'color-scheme: light dark;' 1 "tokens.css: color-scheme follows the OS by default"
count "$fs/_static/tokens.css" ':root\[data-theme="light"\] \{ color-scheme: light; \}' 1 "data-theme=light forces light"
count "$fs/_static/tokens.css" ':root\[data-theme="dark"\] \{ color-scheme: dark; \}' 1 "data-theme=dark forces dark"
count "$fs/_static/tokens.css" ':root, :root\[data-theme\] \{ color-scheme: light;' 1 "print forces light"

echo "== logo"
# Two theme-shipped <img> marks (light + dark), not an inlined brand <svg>;
# the link's aria-label names it in every theme (the light <img> is
# display: none in dark mode) and the dark copy is aria-hidden. width/height
# are each shipped file's viewBox size, rounded (layout box before load).
svg_size() {
    python -c '
import re, sys, xml.etree.ElementTree as ET
vb = ET.parse(sys.argv[1]).getroot().get("viewBox")
w, h = (float(v) for v in re.split(r"[\s,]+", vb.strip())[2:4])
print(f"width=\"{round(w)}\" height=\"{round(h)}\"")
' "$1" 2>/dev/null || echo "width=\"unreadable\" height=\"unreadable\""
}
size_light="$(svg_size "$fs/_static/jupedsim-mark-light.svg")"
size_dark="$(svg_size "$fs/_static/jupedsim-mark-dark.svg")"
echo "      mark sizes: light $size_light, dark $size_dark"
logo_light="<img class=\"book-logo book-logo-light\" src=\"(\\.\\./)*_static/jupedsim-mark-light\\.svg\" alt=\"JuPedSim\" $size_light>"
logo_dark="<img class=\"book-logo book-logo-dark\" src=\"(\\.\\./)*_static/jupedsim-mark-dark\\.svg\" alt=\"\" aria-hidden=\"true\" $size_dark>"
for p in "$page" "$fd/index.html"; do
    exactly "$p" "$logo_light" 1 "light mark <img> with viewBox size (${p#"$out"/})"
    exactly "$p" "$logo_dark" 1 "dark mark <img> with viewBox size, aria-hidden (${p#"$out"/})"
    none "$p" '<a class="book-brand"[^>]*>[[:space:]]*<svg|sodipodi|inkscape:' "no inline brand <svg> (${p#"$out"/})"
    exactly "$p" 'alt="JuPedSim"' 1 "brand named once (${p#"$out"/})"
    exactly "$p" '<a class="book-brand" href="[^"]*" aria-label="JuPedSim">' 1 "brand link aria-label (${p#"$out"/})"
done
# fixture-plain sets logo_dark empty: one logo without the -light class, so
# the dark-mode rules cannot hide it.
exactly "$out/fixture-plain/index.html" "<img class=\"book-logo\" src=\"(\\.\\./)*_static/jupedsim-mark-light\\.svg\" alt=\"JuPedSim\" $size_light>" 1 "single logo when logo_dark is empty"
none "$out/fixture-plain/index.html" 'book-logo-(light|dark)' "single logo has no light/dark class"
exists "$fs/_static/jupedsim-mark-light.svg" "light mark in _static"
exists "$fs/_static/jupedsim-mark-dark.svg" "dark mark in _static"
# vector-effect is not inherited: it must sit on each stroked element, so the
# four '+' registration marks keep their 1.6px stroke at any scale.
for v in light dark; do
    f="$fs/_static/jupedsim-mark-$v.svg"
    exactly "$f" '<path d="M[^"]*" vector-effect="non-scaling-stroke"/>' 4 "non-scaling + marks ($v mark)"
    none "$f" '<g [^>]*vector-effect' "no vector-effect on a <g> ($v mark)"
done
# The full lockups left the theme: no file or reference anywhere.
for d in "$fs" "$fd" "$out/fixture-plain" "$theme_dir/jupedsim_book" "$fixture"; do
    label="${d#"$out"/}"
    absent "$d" 'jupedsim-labs-' "no jupedsim-labs- in ${label#"$repo"/}"
done
for f in "$org/www/conf.py" "$org/docs/conf.py"; do
    [ -f "$f" ] && none "$f" 'jupedsim-labs-' "no jupedsim-labs- in ${f#"$repo"/}"
done
# Theme marks are byte-identical to the logo sources (local checkout only).
logo_src="$HOME/workspaces/jps/jupedsim-labs-logos"
if [ -d "$logo_src" ]; then
    for v in light dark; do
        if cmp -s "$theme_dir/jupedsim_book/static/jupedsim-mark-$v.svg" "$logo_src/jupedsim-mark-$v.svg"; then
            ok "jupedsim-mark-$v.svg equals its source"
        else
            bad "jupedsim-mark-$v.svg differs from $logo_src/jupedsim-mark-$v.svg"
        fi
    done
else
    echo "SKIP: mark sources ($logo_src does not exist)"
fi
exists "$fs/_static/tokens.css" "base stylesheet shipped"
count "$fs/_static/layout.css" '^\.book-brand \.book-logo-dark \{ display: none; \}' 1 "dark logo hidden by default (print, light)"
count "$fs/_static/layout.css" ':root\[data-theme="dark"\] \.book-brand \.book-logo-dark \{ display: block; \}' 1 "dark logo shown for data-theme=dark"
count "$fs/_static/layout.css" ':root:not\(\[data-theme\]\) \.book-brand \.book-logo-dark \{ display: block; \}' 1 "dark logo shown for prefers-color-scheme without JS"
count "$fs/_static/layout.css" ':root\[data-theme="dark"\] \.book-brand \.book-logo-light \{ display: none; \}' 1 "light logo hidden for data-theme=dark"
count "$fs/_static/layout.css" ':root:not\(\[data-theme\]\) \.book-brand \.book-logo-light \{ display: none; \}' 1 "light logo hidden for prefers-color-scheme without JS"
# Theme-switching logo rules sit only inside `@media screen` blocks (print
# keeps the light logo).
if res=$(python -c '
import re, sys
media, bad, n = None, [], 0
for i, line in enumerate(open(sys.argv[1], encoding="utf-8"), 1):
    if re.match(r"@media", line):
        media = line
    elif re.match(r"\S", line):
        media = None
    if "data-theme" in line and ".book-logo" in line:
        n += 1
        if not (media or "").startswith("@media screen"):
            bad.append(str(i))
if n != 4 or bad:
    sys.exit(f"{n} rules, outside @media screen: lines {bad}")
' "$fs/_static/layout.css" 2>&1); then
    ok "logo theme rules screen-only"
else
    bad "logo theme rules screen-only ($res)"
fi
for f in "$theme_dir/jupedsim_book/theme.conf" "$theme_dir/jupedsim_book/__init__.py" \
    "$theme_dir/jupedsim_book/sidebar.html" "$theme_dir/jupedsim_book/topbar.html" \
    "$fixture/conf.py" "$org/www/conf.py" \
    "$org/docs/conf.py"; do
    none "$f" 'brand_svg' "no brand_svg in ${f#"$repo"/}"
done

# Sphinx sorts attributes (<script defer="defer" src=…>, <link rel=… type=… href=…>),
# so match any attribute order; rel="canonical" may point off-site.
ext_script='<script[^>]*src="(https?:)?//'
ext_link='<link[^>]*rel="(stylesheet|preload|modulepreload)"[^>]*href="(https?:)?//'
ext_css="@import|url\\([\"']?(https?:)?//"
no_external() {
    local d="$1" n
    n="$(basename "$d")"
    absent "$d" "$ext_script" "no external script ($n)"
    absent "$d" "$ext_link" "no external stylesheet ($n)"
    absent "$d/_static" "$ext_css" "no external css import/url ($n)"
}
echo "== no external requests"
no_external "$fs"
no_external "$fd"

echo "== real docs"
count "$out/docs/index.html" 'book-version-switcher' 1 "docs version switcher"
exists "$out/docs/api/jupedsim/index.html" "docs api/jupedsim/index.html"
count "$out/docs/index.html" 'class="book-logo book-logo-dark"' 1 "docs logo (light + dark)"
count "$out/docs/404.html" 'toctree-l1' 1 "docs 404 keeps the tree"
count "$out/docs/404.html" '<a class="bracket-label" href="/articles/"' 1 "docs 404 bar nav (Articles)"
for f in "$out/docs/index.html" "$out/docs/404.html"; do
    exactly "$f" "$footer_text" 1 "footer text (${f#"$out"/})"
    exactly "$f" "$footer_links" 1 "footer links (${f#"$out"/})"
done
count "$out/docs/api/jupedsim/index.html" 'data-pagefind-body' 1 "docs api page indexed"
none "$out/docs/_modules/jupedsim/simulation.html" 'data-pagefind-body' "docs _modules page not indexed"
none "$out/docs/genindex.html" 'data-pagefind-body' "docs genindex page not indexed"
# Unresolved autoapi imports are filtered by message in conf.py, never
# suppressed as a whole type (that would hide new gaps in the API reference).
none "$org/docs/conf.py" '"autoapi\.python_import_resolution"' \
    "docs conf does not suppress all autoapi import warnings"

echo "== real vv (V+V report)"
vv_version="v$(python -c 'import jupedsim; print(jupedsim.__version__)')"
vvd="$build_dir/website/vv/$vv_version"
if [ -d "$vvd" ]; then
    exists "$vvd/index.html" "vv index.html ($vv_version)"
    for std in imo iso nist rimea; do
        exists "$vvd/$std/index.html" "vv standard page $std/index.html"
    done
    n_rows=$(find "$vvd/imo" "$vvd/iso" "$vvd/nist" "$vvd/rimea" -maxdepth 1 \
        \( -name 'imo-*.html' -o -name 'iso-*.html' -o -name 'nist-*.html' \
        -o -name 'rimea-*.html' \) | wc -l | tr -d ' ')
    if [ "$n_rows" -eq 70 ]; then ok "vv: 70 row pages"; else bad "vv: 70 row pages (found $n_rows)"; fi
    # Every row offers its notebook for download (executed, or as shipped).
    n_nb=$(find "$vvd/_vv_downloads" -name '*.ipynb' 2>/dev/null | wc -l | tr -d ' ')
    if [ "$n_nb" -eq 70 ]; then ok "vv: 70 notebook downloads"; else bad "vv: 70 notebook downloads (found $n_nb)"; fi
    count "$vvd/rimea/rimea-1.html" 'href="\.\./_vv_downloads/rimea/rimea-1\.ipynb" download=' 1 "vv row page links its notebook download"
    exactly "$vvd/index.html" 'id="book-version-switcher"' 1 "vv version switcher"
    count "$vvd/index.html" '/vv/versions\.json' 1 "vv switcher reads /vv/versions.json"
    exists "$build_dir/website/vv/versions.json" "vv/versions.json"
    count "$vvd/rimea/rimea-1.html" 'data-pagefind-body' 1 "vv row page indexed"
    for f in "$vvd/index.html" "$vvd/rimea/rimea-1.html"; do
        exactly "$f" "$footer_text" 1 "footer text (vv/${f#"$vvd"/})"
        exactly "$f" "$footer_links" 1 "footer links (vv/${f#"$vvd"/})"
    done
    no_external "$vvd"
    if [ -e "$build_dir/website/vv/jupyter_execute" ]; then
        bad "vv: jupyter_execute parked outside the served tree"
    else ok "vv: jupyter_execute parked outside the served tree"; fi
    # No path of the build machine in the report (executed notebooks are
    # stripped by the runner, the report adds none).
    machine=$(printf '%s|%s|/home/|/tmp/' "$(cd "$repo" && pwd -P)" "$(cd "$build_dir" && pwd -P)" |
        sed 's/[.[\*^$()+?{}]/\\&/g')
    absent "$vvd" "$machine" "vv: no machine paths"
else
    echo "SKIP: real vv ($vvd does not exist; ninja website-vv-fast builds it)"
fi

echo "== real www"
if [ "$have_www" -eq 1 ]; then
    exists "$out/www/index.html" "www index.html"
    exists "$out/www/404.html" "www 404.html"
    count "$out/www/index.html" 'class="book-logo book-logo-dark"' 1 "www logo (light + dark)"
    exists "$out/www/notes/feed.xml" "www notes/feed.xml"
    for f in "$out/www/index.html" "$out/www/404.html" "$out/www/notes/2026-09-28-writing-guide.html"; do
        exactly "$f" "$footer_text" 1 "footer text (${f#"$out"/})"
        exactly "$f" "$footer_links" 1 "footer links (${f#"$out"/})"
    done
    no_external "$out/www"
    # Build-time MathML: accents keep their scripts to the right, numbered
    # equations show "(n)", amsmath environments render as tables.
    g="$out/www/notes/2026-09-28-writing-guide.html"
    none "$g" '<munderover>' "www math: accent + subscript is not an under/over script"
    count "$g" '<span class="eqno">\(1\)' 1 "www math: equation number"
    count "$g" '<mtable' 1 "www math: amsmath align rendered"
    count "$g" 'id="notebook-articles"' 1 "writing guide documents notebook articles"
    # Landing page: hero with buttons (the first into /docs/stable/, its
    # target exists in the docs build) + [V+V] rows into /vv/stable/ (each
    # target is a page of the report project) + articles/dev notes rows
    # (<= 5 each).
    si="$out/www/index.html"
    exactly "$si" '<main class="book book--no-tree book--landing">' 1 "www index is the landing page"
    exactly "$si" '<h1 class="hero-title">Pedestrian dynamics, simulated</h1>' 1 "www landing: hero title"
    exactly "$si" '<a class="btn btn-solid" href="/docs/stable/notebooks/getting_started\.html">Run your first simulation →</a>' 1 "www landing: first simulation -> getting started"
    exactly "$si" '<a class="btn btn-icon" href="https://github\.com/PedestrianDynamics/jupedsim"' 1 "www landing: GitHub icon button"
    exactly "$si" '<a class="btn" href="/vv/stable/">Verification results</a>' 1 "www landing: Verification results -> /vv/stable/"
    exactly "$si" 'class="hf-alert"' 1 "www landing: hero figure"
    exactly "$si" 'id="toc-control"|class="book-toc"|book-pagenav|class="report-header"' 0 "www landing: no TOC, prev/next or report header"
    exactly "$si" '<div class="rows docutils container">' 1 "www landing: [V+V] rows"
    none "$si" '<li><p><a href="/docs/' "www landing: no docs rows (the bar links the docs)"
    exactly "$si" '<ul class="post-rows">' 2 "www landing: articles + dev notes rows"
    exactly "$si" '<h2><a class="reference internal" href="(articles|notes)/index\.html">' 2 "www landing: section labels link to their index"
    exactly "$si" '<div class="hero-text" data-pagefind-body>' 1 "www landing: hero text indexed by Pagefind"
    exactly "$org/www/index.md" ':limit: 5' 2 "www landing: rows limited to 5"
    if res=$(python - "$si" "$out/docs" <<'P'
import pathlib, re, sys
html = pathlib.Path(sys.argv[1]).read_text(encoding="utf-8")
docs = pathlib.Path(sys.argv[2])
links = re.findall(r'<a class="btn[^"]*" href="/docs/stable/([^"]*)">', html)
missing = [r for r in links if not (docs / (r or "index.html")).is_file()]
print(f"{len(links)} buttons, missing: {missing or '-'}")
sys.exit(not links or bool(missing))
P
    ); then ok "www landing: docs buttons exist in the docs build ($res)"
    else bad "www landing: docs buttons exist in the docs build ($res)"; fi
    if res=$(python - "$si" "$org/vv" <<'P'
import pathlib, re, sys
html = pathlib.Path(sys.argv[1]).read_text(encoding="utf-8")
vv = pathlib.Path(sys.argv[2])
rows = re.findall(r'<li><p><a href="/vv/stable/([^"]*)\.html">', html)
missing = [r for r in rows if not (vv / f"{r}.md").is_file()]
print(f"{len(rows)} rows, missing: {missing or '-'}")
sys.exit(len(rows) != 5 or bool(missing))
P
    ); then ok "www landing: V+V rows are pages of the report ($res)"
    else bad "www landing: V+V rows are pages of the report ($res)"; fi
    none "$out/www/index.html" 'Last updated' "www pages carry no build-date footer"
    none "$out/www/notes/2026-09-28-writing-guide.html" 'Last updated' "notes carry no build-date footer"
    # /notes/ is the archive: it lists every note (only the landing page is limited).
    none "$org/www/notes/index.md" ':limit:' "notes archive has no :limit:"
    n_notes=$(find "$org/www/notes" -name '20*.md' | wc -l | tr -d ' ')
    exactly "$out/www/notes/index.html" 'class="post-row"' "$n_notes" "notes archive lists all $n_notes notes as rows"
    exactly "$out/www/notes/index.html" '<span class="post-row-desc">' "$n_notes" "notes archive rows have descriptions"
    # /articles/: rows with descriptions; the hidden toctree keeps prev/next.
    n_art=$(find "$org/www/articles" \( -name '*.md' -o -name '*.ipynb' \) ! -name 'index.*' | wc -l | tr -d ' ')
    exactly "$out/www/articles/index.html" 'class="post-row"' "$n_art" "articles index lists all $n_art articles as rows"
    exactly "$out/www/articles/index.html" '<span class="post-row-desc">' "$n_art" "articles index rows have descriptions"
    none "$out/www/articles/index.html" 'toctree-l1' "articles toctree is hidden (no visible entries)"
    exactly "$out/www/articles/index.html" 'book-pagenav' 0 "articles index: no prev/next (would repeat its first row)"
    exactly "$out/www/articles/index.html" 'class="report-kicker"' 0 "articles index: no kicker"
    exactly "$out/www/notes/index.html" 'book-pagenav' 0 "notes index: no prev/next"
    first_art=$(awk '/^```\{toctree\}/{t=1; next} t && /^```/{exit} t && NF && !/^:/{print; exit}' "$org/www/articles/index.md")
    count "$out/www/articles/$first_art.html" 'class="book-pagenav-prev" href="index\.html" rel="prev"' 1 "first article ($first_art) <- articles index"
else
    bad "real www built (jupedsim.org/www/conf.py missing)"
fi

echo "== shotdiff"
# shotdiff.py: nothing to compare is an error (exit 2), not a pass.
mkdir -p "$out/sd/empty" "$out/sd/a" "$out/sd/b"
python -c 'import sys; from PIL import Image; Image.new("RGB", (2, 2)).save(sys.argv[1])' "$out/sd/a/x.png"
python "$theme_dir/tests/shotdiff.py" "$out/sd/empty" "$out/sd/b" --out "$out/sd/d" >"$out/sd/empty.log" 2>&1
rc=$?
if [ "$rc" -eq 2 ] && grep -q 'SHOTDIFF nothing compared' "$out/sd/empty.log"; then ok "shotdiff: empty baseline exits 2"
else bad "shotdiff: empty baseline exits 2 (rc $rc: $(tail -1 "$out/sd/empty.log"))"; fi
python "$theme_dir/tests/shotdiff.py" "$out/sd/a" "$out/sd/b" --out "$out/sd/d" --common >"$out/sd/common.log" 2>&1
rc=$?
if [ "$rc" -eq 2 ]; then ok "shotdiff: --common with no shared names exits 2"
else bad "shotdiff: --common with no shared names exits 2 (rc $rc: $(tail -1 "$out/sd/common.log"))"; fi

# jps_website_tooling against a fake gh-pages tree: the pre-2.0 docs/stable
# stub dir becomes a symlink (versions), Pagefind indexes the www pages plus a 2.x
# docs/stable only (pagefind). Every page carries data-pagefind-body and a
# unique word, so only the staging scope of the indexer keeps a page out.
echo "== gh-pages layout"
t="$out/ghpages"
ghp_page() {
    mkdir -p "$(dirname "$t/$1")"
    printf '<!doctype html><html lang="en"><head><title>%s</title></head><body><main data-pagefind-body><h1>%s</h1><p>%s page</p></main></body></html>\n' \
        "$2" "$2" "$2" >"$t/$1"
}
# pf_urls NAME — decompress the Pagefind fragments under $t/pagefind into
# $out/NAME (one "URL CONTENT" line per indexed page).
pf_urls() {
    python - "$t/pagefind/fragment" >"$out/$1" <<'EOF'
import gzip, json, pathlib, sys
for f in sorted(pathlib.Path(sys.argv[1]).glob("*.pf_fragment")):
    data = gzip.decompress(f.read_bytes())
    frag = json.loads(data[data.index(b"{") :])
    print(frag["url"], frag["content"])
EOF
}
# Migrated layout: the www pages at the root, the hand-curated 1.x docs under
# docs/v1x (with their own versions.json), no legacy root dirs.
ghp_page index.html sitehome
ghp_page notes/n.html sitenote
ghp_page docs/v1x/v1.4.1/index.html archiveolder
ghp_page docs/v1x/v1.4.2/index.html archiveold
echo '[{"name": "v1.4.2", "url": "https://www.jupedsim.org/docs/v1x/v1.4.2/", "preferred": true}, {"name": "v1.4.1", "url": "https://www.jupedsim.org/docs/v1x/v1.4.1/"}]' >"$t/docs/v1x/versions.json"
ghp_page docs/stable/index.html stubpage
ghp_page docs/v2.0.0/index.html twozero
ghp_page docs/v2.1.0/index.html twoone

# pf_build LOG — rebuild $t/pagefind with the tooling package.
pf_build() { PYTHONPATH="$org/tools" python -m jps_website_tooling build-search-index "$t" >"$out/$1" 2>&1; }
if pf_build ghpages-pf1.log; then
    ok "jps_website_tooling build-search-index before 2.0 (stub dir)"
    pf_urls ghpages-urls-stub.txt
    exactly "$out/ghpages-urls-stub.txt" '^/' 2 "before 2.0: only the 2 www pages indexed"
    none "$out/ghpages-urls-stub.txt" '^/docs' "before 2.0: no docs or stub pages indexed"
else
    bad "jps_website_tooling build-search-index before 2.0 (log: $out/ghpages-pf1.log)"
fi

# versions.json and the stable link come from jps_website_tooling (tested in
# jupedsim.org/tools/tests/test_versions.py); only the link is needed here.
if PYTHONPATH="$org/tools" python -m jps_website_tooling versions "$t/docs" >"$out/ghpages-versions.log" 2>&1 &&
    [ "$(readlink "$t/docs/stable")" = "v2.1.0" ]; then
    ok "jps_website_tooling versions: docs/stable -> v2.1.0"
else
    bad "jps_website_tooling versions: docs/stable -> v2.1.0 (log: $out/ghpages-versions.log)"
fi

if pf_build ghpages-pf2.log; then
    ok "jps_website_tooling build-search-index after 2.x (symlink)"
    pf_urls ghpages-urls-2x.txt
    exactly "$out/ghpages-urls-2x.txt" '^/' 3 "2.x: www pages + docs/stable indexed"
    count "$out/ghpages-urls-2x.txt" '^/docs/stable/ .*twoone' 1 "2.x: docs/stable indexed from the newest version"
    none "$out/ghpages-urls-2x.txt" 'stubpage' "2.x: stub page not indexed"
    none "$out/ghpages-urls-2x.txt" '^/docs/(v1x|v2)' "2.x: no 1.x or versioned docs pages indexed"
else
    bad "jps_website_tooling build-search-index after 2.x (log: $out/ghpages-pf2.log)"
fi

# The V+V report: vv/stable (a symlink, written by the versions subcommand as
# publish vv does) is indexed like docs/stable; the versioned report
# directories are not.
ghp_page vv/v2.0.0/index.html vvreportzero
ghp_page vv/v2.1.0/index.html vvreportone
if PYTHONPATH="$org/tools" python -m jps_website_tooling versions "$t/vv" >"$out/ghpages-versions-vv.log" 2>&1 &&
    [ "$(readlink "$t/vv/stable")" = v2.1.0 ] &&
    grep -q '"https://www.jupedsim.org/vv/stable/"' "$t/vv/versions.json"; then
    ok "jps_website_tooling versions: vv/stable -> v2.1.0, vv URLs"
else
    bad "jps_website_tooling versions: vv/stable -> v2.1.0, vv URLs (log: $out/ghpages-versions-vv.log)"
fi
if pf_build ghpages-pf3.log; then
    ok "jps_website_tooling build-search-index with the V+V report"
    pf_urls ghpages-urls-vv.txt
    exactly "$out/ghpages-urls-vv.txt" '^/' 4 "vv: www pages + docs/stable + vv/stable indexed"
    count "$out/ghpages-urls-vv.txt" '^/vv/stable/ .*vvreportone' 1 "vv: vv/stable indexed from the newest version"
    none "$out/ghpages-urls-vv.txt" '^/vv/v2|vvreportzero' "vv: no versioned report pages indexed"
else
    bad "jps_website_tooling build-search-index with the V+V report (log: $out/ghpages-pf3.log)"
fi
echo "== build info strip"
bi="$out/fixture-buildinfo"
none "$fs/index.html" 'build-info' "no build info: no strip (site)"
none "$fd/index.html" 'build-info' "no build info: no strip (docs)"
exactly "$bi/index.html" '<div class="build-info" data-pagefind-ignore>' 1 "build info: strip, not indexed"
exactly "$bi/index.html" '<code>012345678</code>' 1 "build info: short sha"
exactly "$bi/index.html" "href=\"https://github\\.com/PedestrianDynamics/jupedsim/commit/$bi_sha\"" 1 "build info: commit link"
exactly "$bi/index.html" 'href="https://github\.com/PedestrianDynamics/jupedsim/actions/runs/1">workflow run</a>' 1 "build info: run link"
exactly "$bi/index.html" 'Nightly &lt;build&gt; of master' 1 "build info: label escaped"
before "$bi/index.html" '<body' 'class="build-info"' 'class="site-bar"' "build info: strip before the top bar"
if res=$(python - "$bi" 2>&1 <<'P'
import pathlib, sys
pages = sorted(pathlib.Path(sys.argv[1]).rglob("*.html"))
wrong = [str(p) for p in pages if p.read_text(encoding="utf-8").count('class="build-info"') != 1]
print(f"{len(pages)} pages, wrong: {wrong or '-'}")
sys.exit(not pages or bool(wrong))
P
); then ok "build info: one strip on every page ($res)"
else bad "build info: one strip on every page ($res)"; fi
if res=$(cd "$theme_dir" && python - 2>&1 <<'P'
import json, sys
import jupedsim_book as jb
good = {"label": "L", "sha": "abcdef1", "url": "https://x.org/c", "built_at": "t", "run_url": "https://x.org/r"}
bad_values = [
    "not json", "[]", json.dumps({**good, "extra": "x"}),
    json.dumps({k: v for k, v in good.items() if k != "sha"}),
    json.dumps({**good, "sha": "ABCDEF1"}), json.dumps({**good, "sha": "abc"}),
    json.dumps({**good, "url": "http://x.org/c"}), json.dumps({**good, "run_url": "/r"}),
    json.dumps({**good, "label": ""}), json.dumps({**good, "built_at": 5}),
]
wrong = []
if jb.build_info(None) is not None or jb.build_info("  ") is not None:
    wrong.append("empty")
if jb.build_info(json.dumps(good)) != good:
    wrong.append("good")
for raw in bad_values:
    try:
        jb.build_info(raw)
        wrong.append(raw)
    except ValueError:
        pass
print(wrong or f"all {len(bad_values) + 3} cases")
sys.exit(bool(wrong))
P
); then ok "build info parsing ($(echo "$res" | tail -1))"
else bad "build info parsing ($res)"; fi
if JUPEDSIM_BUILD_INFO='{"label": "x"}' python -m sphinx -q -T -E -b html "$fixture" "$out/fixture-badinfo" >"$out/fixture-badinfo.log" 2>&1; then
    bad "build info: an invalid value fails the build"
elif grep -q 'JUPEDSIM_BUILD_INFO' "$out/fixture-badinfo.log"; then
    ok "build info: an invalid value fails the build"
else bad "build info: an invalid value fails the build (no message: $out/fixture-badinfo.log)"; fi
exactly "$theme_dir/jupedsim_book/static/layout.css" '^\.build-info \{' 1 "build info: styles in layout.css"
echo "== requirements"
# The website build (build-website action) gets Pagefind
# only from jupedsim.org/www/requirements.txt.
count "$org/www/requirements.txt" '^pagefind\[bin\]~=1\.5$' 1 "jupedsim.org/www/requirements.txt pins pagefind[bin]"

echo
echo "$pass ok / $fail fail"
if [ -n "$keep" ]; then echo "outputs kept in $out"; fi
if [ "$fail" -ne 0 ]; then
    echo "CHECK FAILED"
    exit 1
fi
echo "CHECK PASSED"
