# SPDX-License-Identifier: LGPL-3.0-or-later
"""Internal: support code of the V+V notebooks. No API guarantees.

Ported from jupedsim-web-community (7e7bd6f): the shared V+V helpers
(:mod:`.helpers`), the scenario builders of the standards
(:mod:`.builders`), the pre-evacuation time distributions
(:mod:`.premovement`) and the movement-disability study
(:mod:`.movement_disability`). Importing this package imports none of
them; modules that need the optional V+V dependencies raise an
``ImportError`` naming ``jupedsim[vv]`` when one is missing.
"""
