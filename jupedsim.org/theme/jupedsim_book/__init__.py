# SPDX-License-Identifier: LGPL-3.0-or-later
"""Sphinx theme/extension ``jupedsim_book``: page-context keys for the templates."""

import datetime
import functools
import json
import math
import os
import re
import xml.etree.ElementTree as ET

from docutils import nodes
from pygments.formatters import HtmlFormatter
from sphinx.errors import ExtensionError
from sphinx.util import logging

from . import mathml

logger = logging.getLogger(__name__)

_SKIP_TOC_PAGES = {"search", "genindex", "py-modindex"}
_HIDDEN_NODES = (nodes.raw, nodes.comment, nodes.system_message)


_NAV_KEYS = ("title", "url", "section", "prefix", "external", "icon")


@functools.cache
def _warn_nav_item(entry, option="nav_items"):
    """Warn once per build about an unusable ``nav_items`` entry."""
    logger.warning(
        "jupedsim_book: %s entry %s has no title/url; skipped", option, entry
    )


@functools.cache
def _warn_option(option, value, shape):
    """Warn once per build about a theme option of the wrong type."""
    logger.warning(
        "jupedsim_book: %s must be a %s (set it in conf.py); got %s; ignored",
        option,
        shape,
        value,
    )


def _as_bool(value):
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes", "on")
    return bool(value)


def _nav_items(value, option="nav_items"):
    """Normalise ``nav_items``, ``footer_links`` or ``bar_links`` to dicts.

    Accepts a list of dicts or a single dict, as set in ``conf.py``; empty
    (``None``, ``""``: the ``theme.conf`` default) is ``[]``. Anything else,
    e.g. a string from ``-D``, is ignored with a warning. Keeps ``title``,
    ``url``, ``section``, ``prefix``, ``icon`` (strings) and ``external``
    (bool); other keys are dropped. Entries without ``title``/``url`` are skipped with a
    warning.
    """
    if value is None or value == "":
        return []
    if isinstance(value, dict):
        value = [value]
    if not isinstance(value, (list, tuple)):
        _warn_option(option, repr(value), "list of {title, url, ...} dicts")
        return []
    items = []
    for entry in value:
        item = {}
        if isinstance(entry, dict):
            item = {k: entry[k] for k in _NAV_KEYS if entry.get(k) is not None}
        for key in ("title", "url", "section", "prefix", "icon"):
            if key in item:
                item[key] = str(item[key]).strip()
        if not item.get("title") or not item.get("url"):
            _warn_nav_item(repr(entry), option)
            continue
        item["external"] = _as_bool(item.get("external", False))
        items.append(item)
    return items


def _nav_active(items, nav_section, pagename):
    """The page's section: ``nav_section`` if set, else the first item whose
    ``prefix`` the page name starts with; ``""`` when none matches."""
    if nav_section:
        return nav_section
    for item in items:
        prefix = item.get("prefix")
        if prefix and pagename.startswith(prefix):
            return item.get("section", "")
    return ""


def _as_dict(value, option):
    """A dict option as ``{str: str}``; empty is ``{}``, other types warn."""
    if value is None or value == "":
        return {}
    if isinstance(value, dict):
        return {str(k): str(v) for k, v in value.items()}
    _warn_option(option, repr(value), "dict")
    return {}


def _as_list(value):
    """A list option as strings; a string is split at commas (theme.conf)."""
    if not value:
        return []
    if isinstance(value, str):
        return [p.strip() for p in value.split(",") if p.strip()]
    if isinstance(value, (list, tuple, set)):
        return [str(v) for v in value]
    return []


_CODE_BLOCK_RE = re.compile(
    r'(<div class="highlight-(?!(?:default|none|text) )([\w+#.-]+) notranslate")'
    r"(?![^>]*\sdata-lang=)(?=[\s>])"
)
_LANG_ALIASES = {
    "ipython3": "python",
    "ipython": "python",
    "python3": "python",
    "py": "python",
}


def _tag_code_block(match):
    lang = match.group(2)
    label = _LANG_ALIASES.get(lang, lang)
    return f'{match.group(1)} data-lang="{label}"'


def add_code_langs(body: str) -> str:
    """Tag highlighted code blocks with ``data-lang`` for the CSS label.

    Skips ``default``/``none``/``text`` and maps IPython/Python aliases to
    ``python``. Further attributes after ``class`` (e.g. the ``id`` of a
    ``:name:``d block) are kept. Idempotent: tags that already carry
    ``data-lang`` are left alone. Blocks with extra classes before
    ``highlight-*`` (``:class:``) are not labelled.
    """
    return _CODE_BLOCK_RE.sub(_tag_code_block, body)


def _page_date(value):
    """Return ``{"iso", "text"}`` for a front-matter date, or ``None`` if empty.

    Parsed strictly like ``notes.py`` (``date.fromisoformat``); a valid date
    is shown as ``iso``, anything else as plain text with ``iso`` ``None``.
    """
    if isinstance(value, (datetime.date, datetime.datetime)):
        value = value.isoformat()
    text = str(value or "").strip()
    if not text:
        return None
    try:
        iso = datetime.date.fromisoformat(text).isoformat()
    except ValueError:
        return {"iso": None, "text": text}
    return {"iso": iso, "text": iso}


def _svg_size(path: str) -> tuple[int, int] | None:
    """Return the root ``viewBox`` width/height of an SVG, rounded to ints.

    ``None`` (with a warning) when the file is unreadable, not SVG or has no
    usable ``viewBox``. Cached per path and modification time, so each file
    is read (and warned about) once per build, and a long-lived process
    (``sphinx-autobuild``) picks up an edited or newly added logo.
    """
    try:
        mtime = os.stat(path).st_mtime_ns
    except OSError:
        mtime = None
    return _svg_size_at(path, mtime)


@functools.cache
def _svg_size_at(path, mtime):
    """``_svg_size`` for one version (``mtime``) of the file."""
    try:
        with open(path, "rb") as f:
            _, root = next(ET.iterparse(f, events=("start",)))
    except OSError as exc:
        logger.warning("jupedsim_book: cannot read logo %s: %s", path, exc)
        return None
    except (ET.ParseError, StopIteration):
        root = None
    if root is None or root.tag not in (
        "svg",
        "{http://www.w3.org/2000/svg}svg",
    ):
        logger.warning(
            "jupedsim_book: logo %s is not an SVG; <img> gets no width/height",
            path,
        )
        return None
    try:
        _, _, width, height = (
            float(v)
            for v in re.split(r"[\s,]+", root.get("viewBox", "").strip())
        )
    except ValueError:
        width = height = 0.0
    if not all(math.isfinite(v) and v > 0 for v in (width, height)):
        logger.warning("jupedsim_book: logo %s has no usable viewBox", path)
        return None
    return round(width), round(height)


@functools.cache
def _warn_missing_logo(name):
    """Warn once that the logo ``name`` exists in no static directory."""
    logger.warning(
        "jupedsim_book: logo %s is in neither html_static_path nor the "
        "theme's static/; <img> gets no width/height",
        name,
    )


def _logo_size(app, name):
    """``(width, height)`` of the logo ``_static/<name>``; ``None`` if unset.

    Looks the file up where the HTML builder copies it from: project
    ``html_static_path`` entries override the theme's ``static/`` (later
    entries win). A file that exists nowhere is ``None`` with a warning.
    """
    if not name:
        return None
    candidates = [
        os.path.join(app.confdir, entry, name)
        for entry in reversed(app.config.html_static_path)
    ]
    theme = getattr(app.builder, "theme", None)
    for theme_dir in theme.get_theme_dirs() if theme else []:
        candidates.append(os.path.join(theme_dir, "static", name))
    candidates.append(
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", name)
    )
    path = next((c for c in candidates if os.path.isfile(c)), None)
    if path is None:
        _warn_missing_logo(name)
        return None
    return _svg_size(os.path.normpath(path))


def _is_hidden_text(node):
    """True if a text node is not reader-visible prose (raw/cell output)."""
    parent = node.parent
    while parent is not None:
        if isinstance(parent, _HIDDEN_NODES):
            return True
        if isinstance(parent, nodes.container) and "cell_output" in parent.get(
            "classes", []
        ):
            return True
        parent = parent.parent
    return False


def _count_words(doctree):
    """Count reader-visible words; raw HTML/JS and notebook outputs are skipped."""
    return sum(
        len(node.astext().split())
        for node in doctree.findall(nodes.Text)
        if not _is_hidden_text(node)
    )


_TEMPLATES = {"landing": "landing.html"}
_CTA_KEYS = ("cta_primary", "cta_secondary")


def _page_template(meta, pagename):
    """Template for the front matter ``template`` value, or ``None``.

    ``landing`` selects ``landing.html``; any other non-empty value warns
    (naming the page) and the page keeps the default template.
    """
    value = str(meta.get("template") or "").strip()
    if not value:
        return None
    if value in _TEMPLATES:
        return _TEMPLATES[value]
    logger.warning(
        "jupedsim_book: page %s: unknown template %r (known: %s); "
        "using the default template",
        pagename,
        value,
        ", ".join(sorted(_TEMPLATES)),
        location=pagename,
    )
    return None


def _page_ctas(meta, pagename):
    """Buttons from ``cta_primary``/``cta_secondary``: ``"Label|url"``.

    Split at the first ``|``; label and url are stripped. A value without
    ``|`` or with an empty label or url is skipped with a warning.
    """
    ctas = []
    for key in _CTA_KEYS:
        value = meta.get(key)
        if value is None or not str(value).strip():
            continue
        label, sep, url = str(value).partition("|")
        label, url = label.strip(), url.strip()
        if not sep or not label or not url:
            logger.warning(
                "jupedsim_book: page %s: %s %r is not 'Label|url'; skipped",
                pagename,
                key,
                str(value),
                location=pagename,
            )
            continue
        ctas.append({"label": label, "url": url})
    return ctas


BUILD_INFO_ENV = "JUPEDSIM_BUILD_INFO"
"""Environment variable with the build info shown above the top bar."""

_BUILD_INFO_KEYS = ("label", "sha", "url", "built_at", "run_url")
_BUILD_INFO_SHA = re.compile(r"[0-9a-f]{7,40}")


def build_info(raw: str | None) -> dict[str, str] | None:
    """Parse the value of ``JUPEDSIM_BUILD_INFO``.

    The nightly site sets it so that every page names the commit it was
    built from (``build-info.html``); releases and PR previews leave it
    unset.

    Args:
        raw: The variable's value, or None when it is unset.

    Returns:
        The keys ``label``, ``sha``, ``url``, ``built_at``, ``run_url``, or
        None when the value is unset or blank.

    Raises:
        ValueError: If the value is not a JSON object with exactly these
            keys, a value is not a non-empty string, ``sha`` is not 7 to 40
            lowercase hex digits, or ``url``/``run_url`` is not ``https``.
    """
    if raw is None or not raw.strip():
        return None
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"{BUILD_INFO_ENV} is not JSON: {exc}") from None
    if not isinstance(data, dict) or set(data) != set(_BUILD_INFO_KEYS):
        raise ValueError(
            f"{BUILD_INFO_ENV} must be a JSON object with exactly the keys "
            + ", ".join(_BUILD_INFO_KEYS)
        )
    for key in _BUILD_INFO_KEYS:
        if not isinstance(data[key], str) or not data[key].strip():
            raise ValueError(
                f"{BUILD_INFO_ENV}: {key} must be a non-empty string"
            )
    if not _BUILD_INFO_SHA.fullmatch(data["sha"]):
        raise ValueError(
            f"{BUILD_INFO_ENV}: sha {data['sha']!r} is not 7 to 40 lowercase hex digits"
        )
    for key in ("url", "run_url"):
        if not data[key].startswith("https://"):
            raise ValueError(
                f"{BUILD_INFO_ENV}: {key} {data[key]!r} is not https"
            )
    return {key: data[key] for key in _BUILD_INFO_KEYS}


def _check_build_info(app):
    """Fail the build early on an invalid ``JUPEDSIM_BUILD_INFO``."""
    try:
        build_info(os.environ.get(BUILD_INFO_ENV))
    except ValueError as exc:
        raise ExtensionError(f"jupedsim_book: {exc}") from None


def _on_page_context(app, pagename, templatename, context, doctree):
    meta = context.get("meta") or {}

    # Front matter ``template: landing`` -> landing.html (hero, no TOC,
    # no page nav); its buttons come from cta_primary/cta_secondary, followed
    # by an icon button to the repository URL in cta_github.
    template = _page_template(meta, pagename)
    context["landing"] = template == "landing.html"
    context["page_ctas"] = (
        _page_ctas(meta, pagename) if context["landing"] else []
    )
    context["page_cta_github"] = (
        str(meta.get("cta_github") or "").strip() if context["landing"] else ""
    )

    # Build info strip (nightly site only; see build_info).
    context["build_info"] = build_info(os.environ.get(BUILD_INFO_ENV))

    # Brand <img> width/height from each logo's viewBox (same fallback as
    # topbar.html: an empty logo_dark reuses logo_light).
    logo_light = str(context.get("theme_logo_light") or "").strip()
    logo_dark = str(context.get("theme_logo_dark") or "").strip() or logo_light
    context["logo_light_size"] = _logo_size(app, logo_light)
    context["logo_dark_size"] = _logo_size(app, logo_dark)

    # Top-bar navigation: the item of the page's section is marked active.
    # Only the docs project sets nav_section; it also gets the docs tree.
    nav_section = str(context.get("theme_nav_section") or "").strip()
    items = _nav_items(context.get("theme_nav_items"))
    active = _nav_active(items, nav_section, pagename)
    for item in items:
        item["active"] = bool(active) and item.get("section") == active
    context["nav_items"] = items
    context["docs_tree"] = bool(nav_section)
    context["footer_links"] = _nav_items(
        context.get("theme_footer_links"), "footer_links"
    )
    context["bar_links"] = _nav_items(
        context.get("theme_bar_links"), "bar_links"
    )

    # A section's own index (listing) page is not an article: no prefix
    # kicker, no stats (set ``kicker:`` in its front matter instead).
    def _in_section(prefix):
        return pagename.startswith(prefix) and pagename != prefix + "index"

    kicker_by_prefix = _as_dict(
        context.get("theme_kicker_by_prefix"), "kicker_by_prefix"
    )
    # A section's listing page (``articles/index``, ``notes/index``): its
    # title already names the section and the bar marks it as current, so
    # there is no default kicker, and no prev/next (the next page would be
    # the first row of its own list).
    listing = any(pagename == prefix + "index" for prefix in kicker_by_prefix)

    kicker = meta.get("kicker")
    if not kicker:
        for prefix, value in kicker_by_prefix.items():
            if _in_section(prefix):
                kicker = value
                break
    if not kicker and not listing:
        kicker = context.get("theme_kicker")
    context["page_kicker"] = kicker or ""
    context["pagenav_enabled"] = not listing

    context["page_date"] = _page_date(meta.get("date"))

    stats = None
    if doctree is not None and any(
        _in_section(p) for p in _as_list(context.get("theme_stats_prefixes"))
    ):
        words = _count_words(doctree)
        stats = {"words": words, "minutes": max(1, round(words / 200))}
    context["page_stats"] = stats

    context["pagefind_index"] = (
        doctree is not None
        and not pagename.startswith("_modules/")
        and "nosearch" not in meta
    )

    # notfound.extension rewrites the 404 page's links to absolute ones, so
    # the tree stays valid there; without it the relative links would break.
    context["sidebar_tree"] = (
        pagename != "404" or "notfound.extension" in app.extensions
    )

    context["toc_enabled"] = bool(
        context.get("display_toc")
        and context.get("toc")
        and pagename not in _SKIP_TOC_PAGES
        and not context["landing"]
        and str(meta.get("toc", "")).lower() != "false"
    )

    if "body" in context:
        context["body"] = add_code_langs(context["body"])

    return template


_DARK_PREFIXES = (
    ("@media screen", '[data-theme="dark"] .highlight'),
    (
        "@media screen and (prefers-color-scheme: dark)",
        ":root:not([data-theme]) .highlight",
    ),
)


# Properties a light style may set on a token; a dark rule that does not set
# one resets it, so nothing of the light style shows through.
_TOKEN_RESETS = (
    ("font-weight", "normal"),
    ("font-style", "normal"),
    ("background-color", "transparent"),
    ("border", "0"),
)


def _reset_light_props(rule):
    """Append ``_TOKEN_RESETS`` declarations the rule does not set itself."""
    head, sep, rest = rule.partition("{")
    body, close, tail = rest.partition("}")
    decls = [d.strip() for d in body.split(";") if d.strip()]
    for prop, value in _TOKEN_RESETS:
        if not any(d.startswith(prop) for d in decls):
            decls.append(f"{prop}: {value}")
    return f"{head}{sep} {'; '.join(decls)} {close}{tail}"


def dark_pygments_css(style: str = "github-dark") -> str:
    """Return dark-theme syntax colours for the Pygments style ``style``.

    The token rules are scoped to the dark theme twice: ``data-theme="dark"``
    (set by the head snippet) and, for visitors without JavaScript, a dark
    ``prefers-color-scheme`` without ``data-theme``; both screen-only, so
    print keeps the light colours. Rules reset the font weight and style,
    background and border they do not set, so nothing of the light style
    (bold, italic, ``.cs`` background, ``.err`` border) carries over.
    Emphasised lines (``.hll``) are left to the theme (content.css).

    Args:
        style: Name of a Pygments style.

    Returns:
        The stylesheet text.
    """
    formatter = HtmlFormatter(style=style)
    out = [
        "/* SPDX-License-Identifier: LGPL-3.0-or-later */",
        f"/* Generated by jupedsim_book from the Pygments style {style!r}. */",
    ]
    for media, prefix in _DARK_PREFIXES:
        out.append(media + " {")
        out += [
            "  " + _reset_light_props(line)
            for line in formatter.get_token_style_defs(prefix)
        ]
        out.append("}")
    return "\n".join(out) + "\n"


def _write_dark_pygments(app):
    """Write ``_static/pygments-dark.css`` before any page is written.

    Sphinx copies static files next to it without removing it, and the pages
    then link it with a ``?v=<checksum>`` cache-buster.
    """
    if app.builder.format != "html":
        return
    static = os.path.join(app.outdir, "_static")
    os.makedirs(static, exist_ok=True)
    with open(
        os.path.join(static, "pygments-dark.css"), "w", encoding="utf-8"
    ) as f:
        f.write(dark_pygments_css())


def setup(app):
    app.add_html_theme(
        "jupedsim_book", os.path.dirname(os.path.abspath(__file__))
    )
    # After extension CSS (priority 500: myst-nb, copybutton, graphviz),
    # which the theme restyles, and before the project's html_css_files
    # (800), which override it; order: tokens, content, layout, components.
    for css in ("tokens.css", "content.css", "layout.css", "components.css"):
        app.add_css_file(css, priority=700)
    app.add_css_file("pygments-dark.css", priority=700)
    app.add_js_file("theme.js", loading_method="defer")
    app.add_js_file("search.js", loading_method="defer")
    app.add_js_file("switcher.js", loading_method="defer")
    app.add_js_file("toc.js", loading_method="defer")
    mathml.add_renderer(app)
    app.connect("html-page-context", _on_page_context)
    app.connect("builder-inited", _write_dark_pygments)
    app.connect("builder-inited", _check_build_info)
    return {"parallel_read_safe": True, "parallel_write_safe": True}
