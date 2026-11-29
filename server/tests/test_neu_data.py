"""Routing facts about the real Northeastern data (data/northeastern-boston, from data-prep/scripts/northeastern-boston/).

Pins data fixes, so a refetch that loses one fails here.
"""
from pathlib import Path

import pytest

from loader import load_campus
from query import Route, route

NEU = Path(__file__).parents[2] / "data" / "northeastern-boston"

# On the Ruggles busway south-west of EXP, 57 m in a straight line from its south door.
BUSWAY_NEAR_EXP = (42.33676, -71.08824)
EXP_SOUTH_DOOR = "entrance_66312bf9-78c7-43b2-af6d-7e9207d309cc"


@pytest.fixture(scope="module")
def neu():
    return load_campus(NEU)


@pytest.mark.parametrize("target", [{"to_building": "exp"}, {"to_entrance": EXP_SOUTH_DOOR}])
def test_shared_use_path_by_exp_is_walkable(neu, target):
    # The Pierre Lallement Bike Path (highway=cycleway, foot=designated) was missing from the
    # OSM walk download, so this took a 470-570 m detour; with it the route is ~100 m.
    r = route(neu, *BUSWAY_NEAR_EXP, **target)
    assert isinstance(r, Route)
    assert r.approach_m + r.distance_m < 150
    assert r.entrance_id == EXP_SOUTH_DOOR
