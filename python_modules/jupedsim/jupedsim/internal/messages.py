# SPDX-License-Identifier: LGPL-3.0-or-later
from typing import Protocol


class _Named(Protocol):
    @property
    def id(self) -> int: ...

    @property
    def name(self) -> str: ...


def id_and_name(handle: _Named) -> str:
    """Id of ``handle``, followed by its name, e.g. ``3 (name='wp1')``, or
    ``3 (name='')`` without one, as the messages from C++ name it. Messages put
    the kind in front: ``Target 3 (name='wp1') belongs to another simulation``."""
    return f"{handle.id} (name='{handle.name}')"
