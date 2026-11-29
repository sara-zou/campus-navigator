"""Run from data-prep/: .venv/bin/python -m pytest scripts/northeastern-boston"""
from transform_sidewalks import replace_waypoint_rows


def row(node_id, lat="42.3"):
    return {"node_id": node_id, "x_or_lat": lat}


def test_keeps_entrances_and_replaces_all_waypoints():
    existing = [row("entrance_a"), row("waypoint_1"), row("waypoint_split_entrance_a_0"),
                row("entrance_b"), row("waypoint_gone")]
    new = [row("waypoint_1", lat="42.4"), row("waypoint_new")]
    out = replace_waypoint_rows(existing, new)
    assert [r["node_id"] for r in out] == ["entrance_a", "entrance_b", "waypoint_1", "waypoint_new"]
    assert out[2]["x_or_lat"] == "42.4"   # a moved waypoint takes the new coordinates


def test_idempotent():
    existing = [row("entrance_a"), row("waypoint_1")]
    new = [row("waypoint_1"), row("waypoint_2")]
    once = replace_waypoint_rows(existing, new)
    assert replace_waypoint_rows(once, new) == once


def test_no_waypoints_yet():
    assert replace_waypoint_rows([row("entrance_a")], [row("waypoint_1")]) == [row("entrance_a"), row("waypoint_1")]
