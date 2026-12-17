# SPDX-License-Identifier: LGPL-3.0-or-later
"""Sphinx configuration for the www project of jupedsim.org (landing, articles, notes).

Built from master and published at the root of jupedsim.org; the versioned
documentation lives in ``docs/`` next to this folder and is published under
``/docs/<version>/``.
"""

import os
import sys

_here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(_here, "../theme")))
sys.path.insert(0, os.path.join(_here, "_ext"))

project = "JuPedSim"
copyright = "Forschungszentrum Jülich GmbH, IAS-7"
author = "The JuPedSim Development Team"

extensions = [
    "jupedsim_book",
    "notes",
    "myst_nb",
    "sphinx_copybutton",
    "sphinx_favicon",
    "notfound.extension",
]

exclude_patterns = ["_build", "jupyter_execute", "_ext"]

# -- MyST / notebooks ------------------------------------------------------
myst_enable_extensions = [
    "amsmath",
    "colon_fence",
    "deflist",
    "dollarmath",
    "html_image",
]

# www is not tied to a jupedsim version, so its notebooks are never
# executed: they are rendered with the outputs they were committed with.
nb_execution_mode = "off"

# -- Notes -----------------------------------------------------------------
notes_dirs = ["notes"]
notes_feed_path = "notes/feed.xml"
notes_feed_title = "JuPedSim Dev Notes"

# -- HTML ------------------------------------------------------------------
html_theme = "jupedsim_book"
html_title = "JuPedSim Documentation"
html_theme_path = ["../theme"]
html_baseurl = "https://www.jupedsim.org/"
html_static_path = ["_static"]
html_permalinks_icon = "#"
html_copy_source = False
html_show_sourcelink = False
# Math is rendered to MathML at build time (jupedsim_book/mathml.py), so the
# website makes no request to a MathJax CDN.
html_math_renderer = "mathml"
favicons = [
    {"rel": "icon", "href": "jupedsim-favicon.svg", "type": "image/svg+xml"},
]

html_theme_options = {
    "site_name": "JuPedSim",
    "nav_home_url": "/",
    "nav_items": [
        {
            "title": "Articles",
            "url": "/articles/",
            "section": "articles",
            "prefix": "articles/",
        },
        {
            "title": "Dev Notes",
            "url": "/notes/",
            "section": "notes",
            "prefix": "notes/",
        },
        {"title": "Docs", "url": "/docs/stable/", "section": "docs"},
        {"title": "V+V", "url": "/vv/stable/", "section": "vv"},
        {
            "title": "Docs v1",
            "url": "/docs/v1x/v1.4.2/",
            "section": "docs-v1",
            "external": True,
        },
    ],
    "kicker": "JuPedSim",
    "kicker_by_prefix": {"articles/": "Article", "notes/": "Dev note"},
    "stats_prefixes": ["articles/"],
    "feed_url": "/notes/feed.xml",
    "footer_text": "© JuPedSim contributors · LGPL-3.0",
    "bar_links": [
        {
            "title": "GitHub",
            "url": "https://github.com/PedestrianDynamics/jupedsim",
            "icon": "github",
        },
        {
            "title": "Zenodo (all versions, DOI)",
            "url": "https://doi.org/10.5281/zenodo.1293771",
            "icon": "zenodo",
        },
    ],
    "footer_links": [
        {
            "title": "GitHub",
            "url": "https://github.com/PedestrianDynamics/jupedsim",
        },
        {"title": "Cite", "url": "/#cite-jupedsim"},
        {"title": "RSS", "url": "/notes/feed.xml"},
        {"title": "1.x docs", "url": "/docs/v1x/v1.4.2/"},
    ],
}

# This 404 page is the one GitHub Pages serves for the whole domain.
notfound_urls_prefix = "/"
notfound_context = {
    "title": "Page Not Found",
    "body": (
        "<h1>Page Not Found</h1>\n\n"
        "<p>Unfortunately we couldn't find the content you were looking for.</p>"
    ),
}
