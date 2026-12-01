# SPDX-License-Identifier: LGPL-3.0-or-later
"""Import the optional V+V dependencies on first use.

``jupedsim.internal.scenarios`` imports without pandas, pedpy or joblib;
the functions that need one call :func:`require`, which names the
``jupedsim[vv]`` extra when the package is missing.
"""

from __future__ import annotations

import importlib
from types import ModuleType


def require(name: str) -> ModuleType:
    """Import ``name`` or raise an ImportError naming the ``vv`` extra."""
    try:
        return importlib.import_module(name)
    except ImportError as exc:
        raise ImportError(
            f"{name} is required for the V+V scenario runner; install the "
            'optional dependencies with: pip install "jupedsim[vv]"'
        ) from exc
