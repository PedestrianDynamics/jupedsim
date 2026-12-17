========
Geometry
========

These recipes build the walkable area: from shapely polygons, from a WKT file, and with several floors joined by stairs.
How *JuPedSim* represents the geometry is explained in :doc:`/user_guide/geometry/index`.

Build a Walkable Area with Obstacles
====================================

Any shapely polygon can be a region.
Here two rooms and a corridor are joined with ``union_all``, and a pillar is cut out with ``difference`` and becomes a hole of the region:

.. literalinclude:: geometry/obstacles.py
    :language: python
    :start-after: # [recipe-start]
    :end-before: # [recipe-end]

All 5 agents walk from the left room through the corridor to the exit in the right room.

Full script: :download:`obstacles.py <geometry/obstacles.py>`

Load a Walkable Area from a WKT File
====================================

WKT (well-known text) is a plain text format for polygons, and ``scripts/dxf2wkt.py`` in the repository converts DXF drawings into it.
*JuPedSim* does not read WKT itself: shapely reads the file, and the resulting polygon goes to :class:`~jupedsim.GeometryBuilder` like any other.
This file holds a ``GEOMETRYCOLLECTION``, whose parts are joined into one polygon:

.. literalinclude:: geometry/from_wkt.py
    :language: python
    :start-after: # [recipe-start]
    :end-before: # [recipe-end]

The T-shaped room has an area of 104 m².
The script reads the WKT file from its own folder, so download both files into the same folder.

Full script: :download:`from_wkt.py <geometry/from_wkt.py>`, geometry: :download:`t_shaped_room.wkt <geometry/t_shaped_room.wkt>`

Join Two Floors with a Stair
============================

Every floor is a region at its own ``height``.
``connect_regions`` joins one edge of a region to one edge of another; the connection between them is the stair.
Here a U-shaped stair leads from the ground floor up to a landing and on to the upper floor (``rect`` builds the corner points of a rectangle):

.. literalinclude:: geometry/multi_level.py
    :language: python
    :start-after: # [recipe-start]
    :end-before: # [recipe-end]

Targets and agents name the region they are in, for example ``upper.at(17, 15)``.
The agents start upstairs and leave downstairs; the script prints the heights they are at every 5 s.

Agents do not slow down on a stair: they keep their desired speed, which is horizontal.
Lower it while an agent is on a stair to get realistic evacuation times; see the article
`A Multistory Building </articles/multi-storey-building.html>`__.

Full script: :download:`multi_level.py <geometry/multi_level.py>`
