# SPDX-License-Identifier: LGPL-3.0-or-later
"""HTML math renderer "mathml": math becomes MathML at build time.

A page then needs no MathJax and makes no request to a MathJax CDN. Select it
with ``html_math_renderer = "mathml"``.
"""

import html
import re

from docutils import nodes
from docutils.utils.math import MathError, latex2mathml
from sphinx.util import logging
from sphinx.util.math import get_node_equation_number

# docutils' latex2mathml turns an accent followed by a script (``\vec{F}_i``)
# into an under/over construct, which puts the script below the symbol.
# Attach scripts to the right of accented symbols instead.
_handle_script_or_limit = latex2mathml.handle_script_or_limit


def _script_right_of_accents(node, c, limits=""):
    child = node[-1] if len(node) else None
    if (
        limits == ""
        and child is not None
        and not child.get("movablelimits")
        and not (len(child) and child[0].get("movablelimits"))
    ):
        if (c == "_" and isinstance(child, latex2mathml.mover)) or (
            c == "^" and isinstance(child, latex2mathml.munder)
        ):
            node.pop()
            script = latex2mathml.msub if c == "_" else latex2mathml.msup
            new_node = script(child)
            node.append(new_node)
            return new_node
    return _handle_script_or_limit(node, c, limits)


latex2mathml.handle_script_or_limit = _script_right_of_accents

# MyST's amsmath extension passes whole environments; latex2mathml renders
# their content (rows separated by \\ become an aligned table).
_AMS_ENV = re.compile(
    r"^\s*\\begin\{(equation|align|gather|multline)(\*?)\}(.*)"
    r"\\end\{\1\2\}\s*$",
    re.DOTALL,
)
# TeX sets "/" as an ordinary symbol, without space. MathML makes it an
# operator, and browsers put space around it ("T / 2"): remove that space.
_SOLIDUS = re.compile(r"<mo( [^>]*)?>/</mo>")
logger = logging.getLogger(__name__)


def _mathml(node, block):
    tex = node.astext()
    if block:
        m = _AMS_ENV.match(tex)
        if m:
            tex = m.group(3)
    try:
        return _SOLIDUS.sub(
            r'<mo lspace="0" rspace="0"\1>/</mo>',
            latex2mathml.tex2mathml(tex, as_block=block),
        )
    except MathError as err:
        logger.warning("cannot render math: %s", err, location=node)
        tag = "div" if block else "span"
        return f'<{tag} class="math">{html.escape(node.astext())}</{tag}>'


def _visit_inline_math(self, node):
    self.body.append(_mathml(node, False))
    raise nodes.SkipNode


def _visit_block_math(self, node):
    if node.get("number"):
        self.body.append(f'<div class="math" id="{node["ids"][0]}">')
        number = get_node_equation_number(self, node)
        self.body.append(f'<span class="eqno">({number})')
        self.add_permalink_ref(node, "")
        self.body.append("</span>")
    else:
        self.body.append('<div class="math">')
    self.body.append(_mathml(node, True) + "</div>\n")
    raise nodes.SkipNode


def add_renderer(app):
    """Register the "mathml" HTML math renderer.

    Args:
        app: The Sphinx application.
    """
    app.add_html_math_renderer(
        "mathml",
        (_visit_inline_math, None),
        (_visit_block_math, None),
    )
