"""
Pull Northeastern's Boston campus pedestrian network from OpenStreetMap via osmnx as raw info
"""

from pathlib import Path

import osmnx as ox

CAMPUS_ID = "northeastern-boston"
OUT_PATH = Path(__file__).parent.parent.parent / "raw" / CAMPUS_ID / "sidewalks.graphml"

# excludes properties that sit far outside the walkable core
WEST, SOUTH, EAST, NORTH = -71.095625, 42.333189, -71.080543, 42.347835

# osmnx 2.1.1's network_type="walk" filter, copied rather than imported from its
# private osmnx._overpass so the fetched set is visible here and can't change
# silently on upgrade. It excludes highway=construction, which we keep out (may be closed).
WALK_FILTER = (
    '["highway"]["area"!~"yes"]["access"!~"private"]'
    '["highway"!~"abandoned|bus_guideway|construction|cycleway|motor|no|planned|'
    'platform|proposed|raceway|razed|rest_area|services"]'
    '["foot"!~"no"]["service"!~"private"]'
    '["sidewalk"!~"separate"]["sidewalk:both"!~"separate"]'
    '["sidewalk:left"!~"separate"]["sidewalk:right"!~"separate"]'
)

# The walk filter drops every cycleway, including shared-use paths people walk on
# (e.g. the Pierre Lallement Bike Path by EXP); add the ones open to pedestrians.
SHARED_USE_FILTER = '["highway"="cycleway"]["foot"~"^(yes|designated)$"]["access"!~"private"]'


def main():
    # a cached Overpass response would hide OSM edits made since the last fetch
    ox.settings.use_cache = False
    print(f"Downloading walk network for bbox ({WEST}, {SOUTH}, {EAST}, {NORTH})...")
    # osmnx unions the filters. network_type="walk" is still needed: it's what makes
    # the graph fully bidirectional (a custom filter alone defaults to "all", which
    # keeps oneway tags).
    G = ox.graph_from_bbox(
        bbox=(WEST, SOUTH, EAST, NORTH),
        network_type="walk",
        custom_filter=[WALK_FILTER, SHARED_USE_FILTER],
    )
    print(f"Downloaded {len(G.nodes)} nodes, {len(G.edges)} edges")

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    ox.save_graphml(G, OUT_PATH)
    print(f"Saved raw graph to {OUT_PATH}")


if __name__ == "__main__":
    main()
