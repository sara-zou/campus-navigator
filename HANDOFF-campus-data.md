# Handoff: missing walkways in the Northeastern sidewalk data

Status: diagnosed, not started. Do this on a new branch off `main`, after `indoor-routing` is merged. Don't commit this file.

Working rules (from CLAUDE.md): walk Sara through the plan before editing, leave edits uncommitted until she says commit, and tests ship with the change.

## Problem

Routes on Northeastern sometimes take long detours. The routing is correct for the graph it has. The graph is missing walkable OSM ways, so footways near them end in dead ends.

**Reproducible example** (a test case to pin):
- Campus: `northeastern-boston` (the same rows are copied into `northeastern-boston-demo`).
- Start: a map point at **42.33676, -71.08824**, on the Ruggles busway south-west of EXP. It snaps onto busway `waypoint_61412844`–`waypoint_61412851`, 1.6 m away.
- Walking routes today:
  - to building `exp`: **472 m** (it picks the north door `entrance_fca873e6-59ab-4b9e-8d5b-9d538b043e04`)
  - to the south door `entrance_66312bf9-78c7-43b2-af6d-7e9207d309cc`: **566 m**, though it's **57 m** away in a straight line
  - to footway dead end `waypoint_64030229`: 603 m by graph, 48 m straight
- Six outdoor waypoints within 60 m of the start have degree 1, and they're degree 1 in the raw graphml too.

## Root cause

`data-prep/scripts/northeastern-boston/fetch_sidewalks.py` calls `ox.graph_from_bbox(..., network_type="walk")`. In osmnx 2.1.1, the walk filter is:

```
["highway"]["area"!~"yes"]["access"!~"private"]["highway"!~"abandoned|bus_guideway|construction|cycleway|motor|no|planned|platform|proposed|raceway|razed|rest_area|services"]["foot"!~"no"]["service"!~"private"]["sidewalk"!~"separate"]...
```

1. **`cycleway` is excluded outright, even with `foot=designated`.** Near the example that removes the Pierre Lallement Bike Path (OSM ways 1201197712, 1201197713, 1271777005; `foot=designated`), which runs right past EXP. The Southwest Corridor and other shared-use paths are probably affected too.
2. **`construction` is excluded.** Near the example: ways 1287516990 and 1487051616, which are footway/sidewalk under construction.
3. **osmnx keeps only the largest connected network** (`retain_all=False`), so sidewalks that only connected through the excluded ways are dropped as well (e.g. 1201197711, 1287516993).
4. **The download is stale:** Sept 3, 2026 (`osm3s` timestamp in the cache). Way 89534014, a sidewalk near the example, was edited Oct 3.

Already ruled out: the data-prep scripts cutting edges (`osm_graph.py` only drops self-loops plus `corridor`/`elevator`, 148 edges, deliberately), and pedestrian plaza areas (`area=yes`; the only one nearby is a bus platform).

Not measured: how many dead ends campus-wide come from this. The Overpass query for every cycleway/construction way in the bbox timed out twice (server busy). Worth measuring after the refetch: count degree-1 waypoints before and after.

## Plan

1. **Fetch filter** (`fetch_sidewalks.py`): keep osmnx's walk filter and add shared-use cycleways. osmnx 2.x takes `custom_filter` as a list of filters, which are unioned:
   ```python
   from osmnx._overpass import _get_network_filter  # private; alternatively copy the string from the docstring above
   WALK = _get_network_filter("walk")
   SHARED_USE = '["highway"="cycleway"]["foot"~"^(yes|designated)$"]["access"!~"private"]'
   G = ox.graph_from_bbox(bbox=..., custom_filter=[WALK, SHARED_USE])
   ```
   Check that `custom_filter` lists are supported in the installed version before relying on it. Copying the walk string is safer than importing a private function: ask Sara.
   - **Decision for Sara:** include `highway=construction`? I lean no, since it may really be closed. Wheelchair: cycleway edges get `accessible=True` from `transform_sidewalks.py` (`accessible = "steps" not in tags`), which is reasonable for paved shared-use paths.
2. **The osmnx cache will serve old data.** osmnx caches Overpass responses in `cache/` under the directory it's run from (there's one at `data-prep/scripts/northeastern-boston/cache/`). A new filter changes the cache key, but to be sure the data is fresh, set `ox.settings.use_cache = False` for the fetch or clear the cache folder.
3. **Rerun steps 5–7 only**, from the folder the scripts expect (check each script's paths):
   1. `fetch_sidewalks.py` → `data-prep/raw/northeastern-boston/sidewalks.graphml`
   2. `transform_sidewalks.py` → waypoints and edges
   3. `snap_entrances.py` → replaces every `waypoint_split_*` row and reconnects all 82 entrances
   
   **Never rerun `transform_entrances.py`**: it rebuilds `nodes.csv` from scratch and wipes the waypoints. `fix_building_id_mismatches.py` and `merge_buildings.py` don't need rerunning, since buildings don't change.
4. **Regenerate the demo copy:** `cd data-prep && .venv/bin/python scripts/northeastern-boston-demo/generate.py`. `server/tests/test_demo_data.py` (`test_neu_demo_keeps_every_real_row` / `..._node`) fails until this is done. Check the script's printout of interior nodes outside each outline (last run: sl 6, isec 21, exp 0); the mock interiors attach to real entrance nodes, which don't move.
5. **Pin the example**: add a test (e.g. in `test_demo_data.py`, or a new `test_neu_data.py`) where a walking route from 42.33676, -71.08824 to the EXP south door, or to building `exp`, is well under 100 m. Check the result first and pick a bound with some margin.
6. **Re-verify the facts CLAUDE.md records about the data** ("What the current Northeastern data actually contains"), and update every count:
   - node, waypoint and edge counts (2,060 / 1,978 / 2,727)
   - parallel pairs (24) and False edges (71, all steps)
   - `edge_type` values (new: `cycleway`)
   - components (2: 2,047 + a 13-node island) and that no entrance is on the island
   - wheelchair `no_path` buildings (`wve`, `ha`): they may become reachable
   
   Server tests that pin these numbers will tell you; grep `server/tests` for them.
7. **Run everything:** `cd server && .venv/bin/pytest`, `.venv/bin/pytest tests_e2e` (needs internet), `node --test app/`, `cd data-prep && .venv/bin/python -m pytest scripts/shared`. Then try the example in the browser on both Northeastern campuses.

## Possibly related, out of scope unless Sara wants it

- `osm_graph.py` drops OSM `corridor`/`elevator` ways (148 edges) by design from the outdoor phase. Real indoor shortcuts (through Ruggles, between buildings) are missing as a result. Revisit with "real indoor data for Northeastern" (indoor step 7).
- `README.md` lists the data sources. If the fetch date or filter changes, update the line about OSM data.
