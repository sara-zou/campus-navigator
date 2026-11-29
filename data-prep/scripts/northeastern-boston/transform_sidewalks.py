"""
Normalize the filtered raw OSM walk graph (sidewalks.graphml) into the
project schema: rewrites the waypoint rows of nodes.csv, and writes a new
edges.csv. Filtering/collapsing logic lives in osm_graph.py, shared with
snap_entrances.py.

Idempotent: every waypoint_* row in nodes.csv is replaced from the current
graph each run (so waypoints osmnx no longer has, or that moved in OSM, never
go stale); other rows (entrances) are kept as-is. That also drops the
waypoint_split_* rows, so run snap_entrances.py afterwards, as the pipeline
order already does. edges.csv is fully regenerated each run.
"""

import csv
from pathlib import Path

from osm_graph import CAMPUS_ID, drop_exact_duplicate_rows, load_filtered_graph, waypoint_id

NODES_CSV = Path(__file__).parent.parent.parent.parent / "data" / CAMPUS_ID / "nodes.csv"
EDGES_CSV = Path(__file__).parent.parent.parent.parent / "data" / CAMPUS_ID / "edges.csv"

NODES_FIELDNAMES = ["node_id", "campus_id", "building_id", "floor", "coord_system", "x_or_lat", "y_or_lon", "type", "accessible"]
EDGES_FIELDNAMES = ["from_node", "to_node", "cost", "cost_unit", "edge_type", "accessible"]


def replace_waypoint_rows(existing_rows, waypoint_rows):
    """Keep every non-waypoint row (entrances) in its order, then the new waypoint rows.
    All waypoint_* rows are dropped, waypoint_split_* included (snap_entrances.py rebuilds those)."""
    kept = [row for row in existing_rows if not row["node_id"].startswith("waypoint_")]
    return kept + list(waypoint_rows)


def main():
    G, kept_edges, surviving_node_ids = load_filtered_graph()

    # --- nodes.csv: replace every waypoint row (idempotent) ---
    waypoint_rows = []
    for n in surviving_node_ids:
        attrs = G.nodes[n]
        waypoint_rows.append({
            "node_id": waypoint_id(n),
            "campus_id": CAMPUS_ID,
            "building_id": "",
            "floor": 0,
            "coord_system": "latlon",
            "x_or_lat": attrs["y"],
            "y_or_lon": attrs["x"],
            "type": "waypoint",
            "accessible": "",  # read for entrances only
        })

    with open(NODES_CSV, newline="") as f:
        existing_rows = list(csv.DictReader(f))
    rows = replace_waypoint_rows(existing_rows, waypoint_rows)
    with open(NODES_CSV, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=NODES_FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)

    kept = len(rows) - len(waypoint_rows)
    print(f"Wrote {len(waypoint_rows)} waypoint rows to {NODES_CSV} (kept {kept} other rows, "
          f"dropped {len(existing_rows) - kept} old waypoint rows)")

    # --- edges.csv: fully regenerated each run ---
    edge_rows = []
    for u, v, data, tags in kept_edges.values():
        edge_type = "+".join(tags) if tags else "unknown"
        accessible = "steps" not in tags
        edge_rows.append({
            "from_node": waypoint_id(u),
            "to_node": waypoint_id(v),
            "cost": data.get("length"),
            "cost_unit": "meters",
            "edge_type": edge_type,
            "accessible": accessible,
        })

    edge_rows = drop_exact_duplicate_rows(edge_rows)
    with open(EDGES_CSV, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=EDGES_FIELDNAMES)
        writer.writeheader()
        for row in edge_rows:
            writer.writerow(row)

    print(f"Wrote {len(edge_rows)} edges to {EDGES_CSV}")


if __name__ == "__main__":
    main()
