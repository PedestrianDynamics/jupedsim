# SPDX-License-Identifier: LGPL-3.0-or-later
"""Sphinx configuration of the V+V report of jupedsim.org.

The report shows the outcomes of the V+V notebooks of
``jupedsim.validation_verification`` for one jupedsim version. Set the
environment variable ``JUPEDSIM_VV_RESULTS_DIR`` to the output directory of
``python -m jupedsim.validation_verification`` to show its results and
executed notebooks; without it (fast build) every row shows "Not run". The
notebooks are rendered as executed by the runner, never executed here.
"""

import datetime
import os
import sys

import jupedsim

_here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.normpath(os.path.join(_here, "../theme")))
sys.path.insert(0, os.path.join(_here, "_ext"))

project = "JuPedSim V+V"
author = "The JuPedSim Development Team"
copyright = (
    f"{datetime.datetime.today().year}, Forschungszentrum Jülich GmbH, IAS-7"
)
version = "v" + jupedsim.__version__

extensions = [
    "jupedsim_book",
    "vv_report",
    "myst_nb",
    "sphinx_copybutton",
    "sphinx.ext.mathjax",
]

exclude_patterns = ["_build", "jupyter_execute", "_ext", "**.ipynb_checkpoints"]

# The pages carry the texts of the V+V definitions verbatim (straight quotes).
smartquotes = False

# -- V+V results -----------------------------------------------------------
_results = os.environ.get("JUPEDSIM_VV_RESULTS_DIR", "")
vv_results_dir = os.path.abspath(_results) if _results else ""

# -- MyST / notebooks ------------------------------------------------------
myst_enable_extensions = [
    "amsmath",
    "colon_fence",
    "deflist",
    "dollarmath",
    "html_image",
]
# The runner executed the notebooks; they are rendered with its outputs.
nb_execution_mode = "off"

# -- HTML ------------------------------------------------------------------
html_theme = "jupedsim_book"
html_title = "JuPedSim Documentation"
html_theme_path = ["../theme"]
html_static_path = ["_static"]
html_css_files = ["vv.css"]
html_favicon = "../theme/jupedsim_book/static/jupedsim-favicon.svg"
html_baseurl = "https://www.jupedsim.org/vv/stable/"
html_permalinks_icon = "#"
html_copy_source = False
html_show_sourcelink = False
html_last_updated_fmt = "%Y-%m-%d"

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
            "title": "Notes",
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
    "nav_section": "vv",
    "kicker": "V+V",
    "switcher_json_url": "/vv/versions.json",
    "switcher_version_match": version,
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
