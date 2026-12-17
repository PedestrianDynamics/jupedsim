# SPDX-License-Identifier: LGPL-3.0-or-later
# Configuration file for the Sphinx documentation builder.
#
# For the full list of built-in configuration values, see the documentation:
# https://www.sphinx-doc.org/en/master/usage/configuration.html

# -- Project information -----------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#project-information
import datetime
import logging
import os
import re
import sys

sys.path.insert(
    0, os.path.abspath(os.path.join(os.path.dirname(__file__), "_scripts"))
)
from generate_bibtex import get_latest_jupedsim_bibtex

sys.path.insert(
    0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../theme"))
)

import jupedsim
from sphinx import addnodes
from sphinx.errors import ConfigError

# Notebook kernels inherit the environment, so all of their matplotlib
# figures (including pedpy plots) use the site's plot style.
_MPLSTYLE = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "../theme/jupedsim.mplstyle")
)
if not os.path.isfile(_MPLSTYLE):
    raise ConfigError(f"Plot style not found: {_MPLSTYLE}")
os.environ["MATPLOTLIBRC"] = _MPLSTYLE

project = "JuPedSim"
author = "The JuPedSim Development Team"
copyright = (
    f"{datetime.datetime.today().year}, Forschungszentrum Jülich GmbH, IAS-7"
)

version = "v" + jupedsim.__version__

logging.info(f"Create documentation for JuPedSim {version}")

# -- General configuration ---------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#general-configuration

extensions = [
    "jupedsim_book",
    "sphinx_copybutton",
    "sphinx.ext.viewcode",
    "autoapi.extension",
    "sphinx_favicon",
    "notfound.extension",
    "myst_nb",
    "sphinx.ext.intersphinx",
    "sphinx.ext.napoleon",
    "sphinx.ext.autosectionlabel",
]

templates_path = ["_templates"]
exclude_patterns = []

# -- Linking ---------------------------------------------------------
intersphinx_mapping = {
    "python": ("https://docs.python.org/3/", None),
    "sphinx": ("https://www.sphinx-doc.org/en/master/", None),
    "shapely": ("https://shapely.readthedocs.io/en/2.0.1/", None),
}

# -- Automatic generation of API doc -----------------------------------------
# Analyse the imported (built or installed) package, not python_modules/: the
# native types exist for autoapi only as the pybind11-stubgen stubs
# (pyjupedsim.pyi) that the build generates into the package.
autoapi_dirs = [os.path.dirname(jupedsim.__file__)]
# A build stage keeps symlinks to deleted sources until CMake re-runs; autoapi
# would crash on them with a bare FileNotFoundError.
_DANGLING_LINKS = sorted(
    path
    for root, _, files in os.walk(autoapi_dirs[0])
    for path in (os.path.join(root, name) for name in files)
    if os.path.islink(path) and not os.path.exists(path)
)
if _DANGLING_LINKS:
    raise ConfigError(
        "Dangling symlinks in the analysed jupedsim package (stale build "
        "stage?): "
        + ", ".join(_DANGLING_LINKS)
        + ". Re-run the build (ninja re-runs CMake, which removes them) or "
        "delete them: find <build-dir>/stage -xtype l -delete"
    )
autoapi_root = "api"
autoapi_options = [
    "members",
    "undoc-members",
    "show-inheritance",
    "show-module-summary",
    "imported-members",
]
autoapi_ignore = [
    "**/tests/**",
    "**/internal/**",
]
autoapi_add_toctree_entry = False
autoapi_python_class_content = "class"
autoapi_template_dir = "_templates/autoapi"
autoapi_member_order = "groupwise"
autoapi_python_use_implicit_namespaces = True

add_module_names = False

suppress_warnings = [
    # autosectionlabel creates a label per section title; several pages
    # repeat titles (per model / per example, e.g. "Download"). Sphinx names
    # these warnings by the emitting document, which depends on read order
    # (parallel builds), so no narrower scope is stable.
    "autosectionlabel.*",
]


def _public_name(name):
    """``jupedsim.X`` for a name X that jupedsim exports, else ``name``."""
    short = name.rsplit(".", 1)[-1]
    if name.startswith("jupedsim.") and short in jupedsim.__all__:
        return f"jupedsim.{short}"
    return name


# jupedsim.pyjupedsim must be analysed so that autoapi can resolve the
# re-exports in jupedsim, but its own page would duplicate every native type
# under an internal path (and make cross-references ambiguous). It is a single
# stub module and therefore dropped by the module rule below.
def skip_rules(app, what, name, obj, skip, options):
    if what == "module":
        skip = True
    if what == "class":
        # A private base class is not part of the API, e.g. the one Waypoint and
        # Exit share; a public one is shown by its short name, as in signatures.
        obj.bases = [
            _public_name(base).removeprefix("jupedsim.")
            for base in obj.bases
            if not base.rsplit(".", 1)[-1].startswith("_")
        ]
    if what == "method":
        if name.endswith("as_native"):
            skip = True
        if "tracing" in name:
            skip = True
        if "get_last_trace" in name:
            skip = True
    return skip


# jupedsim.internal.{aabb,grid,messages,tracing,scenarios.simulation_init} are
# excluded via autoapi_ignore, so autoapi cannot resolve imports from them and
# drops the imported names. Only these known imports are silenced; any other
# unresolved import (including jupedsim.pyjupedsim, which must resolve through
# the stubs) fails a -W build.
# Known gap: the Python tracing helpers (Timer, trace_event from
# jupedsim.internal.tracing) are missing from the API reference.
_KNOWN_UNRESOLVED_IMPORT = re.compile(
    r"Cannot resolve import of unknown module "
    r"jupedsim\.internal\.(aabb|grid|messages|tracing|scenarios\.simulation_init) in "
)


class _KnownUnresolvedImportFilter(logging.Filter):
    def filter(self, record):
        return not _KNOWN_UNRESOLVED_IMPORT.match(record.getMessage())


# The docs build warns and continues without network. CI builds with -W
# (build-website, strict by default), so network failures (Zenodo, intersphinx hosts)
# are printed to stderr instead of being Sphinx warnings: an outage must not
# fail a PR or release build. Sphinx gives the intersphinx fetch warning no
# type, so suppress_warnings cannot target it; this filter takes it out of the
# warning count and prints it instead. Every other warning stays fatal.
def _warn_network(message):
    print(f"WARNING (network, not fatal): {message}", file=sys.stderr)


class _UnreachableInventoryFilter(logging.Filter):
    def filter(self, record):
        message = record.getMessage()
        if record.levelno == logging.WARNING and message.startswith(
            "failed to reach any of the inventories"
        ):
            _warn_network(message)
            return False
        return True


# The API is used as ``import jupedsim as jps``; the modules its names are
# defined in are not part of it. Signatures show types by their short name,
# e.g. ``Location``, and references to a name under its defining module, e.g.
# ``jupedsim.pyjupedsim.Location``, resolve to its public name.
python_use_unqualified_type_names = True


def resolve_to_public_name(app, env, node, contnode):
    target = node.get("reftarget", "")
    if node.get("refdomain") != "py" or not target.startswith("jupedsim."):
        return None
    public = _public_name(target)
    if public != target:
        resolved = env.get_domain("py").resolve_xref(
            env, node["refdoc"], app.builder, node["reftype"], public, node, contnode
        )
        if resolved is not None:
            return resolved
    # A type in a signature without a documented target, e.g. the alias
    # jupedsim.route.Transition or Timer: its short name, without a link.
    if node.next_node(addnodes.pending_xref_condition) is not None:
        return contnode
    return None


def setup(sphinx):
    sphinx.connect("autoapi-skip-member", skip_rules)
    sphinx.connect("missing-reference", resolve_to_public_name)
    logging.getLogger("sphinx.autoapi._mapper").addFilter(
        _KnownUnresolvedImportFilter()
    )
    logging.getLogger("sphinx.sphinx.ext.intersphinx").addFilter(
        _UnreachableInventoryFilter()
    )


# -- Automatic execution of jupyter notebooks --------------------------------
nb_execution_excludepatterns = []
nb_execution_timeout = 900
# Execute in a temporary directory so the trajectory files the notebooks write
# stay out of the source tree. Notebooks that read data files relative to
# themselves opt out in their metadata ("mystnb": {"execution_in_temp": false}).
# A FileNotFoundError for demo-data/... under a temporary path during the docs
# build means the notebook reads such a file and needs that opt-out.
nb_execution_in_temp = True
myst_enable_extensions = [
    "amsmath",
    "colon_fence",
    "deflist",
    "dollarmath",
    "html_image",
]

nb_execution_raise_on_error = True

# -- Options for HTML output -------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#options-for-html-output

html_theme = "jupedsim_book"
html_title = "JuPedSim Documentation"
html_theme_path = ["../theme"]
html_static_path = ["_static"]
html_baseurl = "https://www.jupedsim.org/docs/stable/"
html_permalinks_icon = "#"
# Math is rendered to MathML at build time (jupedsim_book/mathml.py), so the
# docs make no request to a MathJax CDN.
html_math_renderer = "mathml"
html_copy_source = False
html_show_sourcelink = False
html_last_updated_fmt = "%Y-%m-%d"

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
            "url": "/docs/v1x/",
            "section": "docs-v1",
            "external": True,
        },
    ],
    "nav_section": "docs",
    "kicker": "Docs",
    "switcher_json_url": "/docs/versions.json",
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
        {"title": "1.x docs", "url": "/docs/v1x/"},
    ],
}

notfound_urls_prefix = "/docs/stable/"
notfound_context = {
    "title": "Page Not Found",
    "body": (
        "<h1>Page Not Found</h1>\n\n"
        "<p>Unfortunately we couldn't find the content you were looking for.</p>"
    ),
}

# -- Options for EPUB output
epub_show_urls = "footnote"

# -- Automatic fetch citation info from zenodo --------------------------------
try:
    bibtex = get_latest_jupedsim_bibtex(version)
except Exception as e:
    bibtex = None
    _fetch_error = e
else:
    _fetch_error = None

if bibtex is None:
    _warn_network(
        f"Could not fetch bibtex for JuPedSim {version} from Zenodo"
        + (f" ({_fetch_error})" if _fetch_error else "")
        + "; writing a placeholder citation file"
    )
    bibtex = (
        f"% Citation information for JuPedSim {version} could not be fetched.\n"
        "% Please check on Zenodo: https://doi.org/10.5281/zenodo.1293771\n"
    )
else:
    logging.info(f"Bibtex fetched successfully:\n{bibtex}")

output_dir = os.path.join(os.path.dirname(__file__), "citation")
os.makedirs(output_dir, exist_ok=True)
with open(os.path.join(output_dir, "jupedsim_bibtex.bib"), "w") as f:
    f.write(bibtex)
