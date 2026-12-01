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
    """Import ``name`` or raise an ImportError naming the ``vv`` extra.

    Only a missing ``name`` package is translated; an installed package
    that fails to import (broken build, missing sub-dependency) raises its
    own error unchanged.

    Args:
        name: Module to import, e.g. ``"pandas"`` or ``"matplotlib.pyplot"``.

    Returns:
        The imported module.

    Raises:
        ImportError: the package is not installed (names ``jupedsim[vv]``).
    """
    try:
        return importlib.import_module(name)
    except ModuleNotFoundError as exc:
        top_level = name.partition(".")[0]
        if (exc.name or "").partition(".")[0] != top_level:
            raise
        raise ImportError(
            f"{name} is required for the V+V scenario runner; install the "
            'optional dependencies with: pip install "jupedsim[vv]"'
        ) from exc
