# Campus Navigator

Campus navigation that routes you to a building's **entrance**, not just the building, and on inside to the room.

[**Live demo**](https://campus-navigator-a94m.onrender.com/?campus=northeastern-boston-demo)

Map apps usually route you to a building as a single point. On a campus, a building can have five or more doors, and only some of them are accessible. Campus Navigator models each entrance as its own routable point and picks the best door for how you're travelling: walking, or wheelchair-accessible paths only. Buildings with an indoor map continue the route inside, floor by floor, using stairs or elevators.

The first supported campus is **Northeastern University (Boston)**, but the code is campus-agnostic: every campus is just a folder of CSV files, so it supports any uploaded campus.

![Routing to a building entrance](images/route.png)

## Features

- **Routes to the best entrance** for how you travel, or to a specific door you pick on the map.
- **Indoor routing** to or from a room on any floor, by stairs or elevator, with a schematic plan for each floor.
- **Walk and wheelchair modes.** Wheelchair routes use only paths, doors and elevators known to be accessible. Walking routes flag steps.
- **Start anywhere:** your GPS location, a map click, a building, a door or a room.
- **Two-level search:** buildings and places across the campus, then rooms inside a building.
- **Multiple campuses**, each one a folder of CSV files.

| Door popup | Steps warning | Wheelchair mode |
|---|---|---|
| ![Door popup](images/door-popup.png) | ![Steps warning](images/steps-warning.png) | ![Wheelchair route](images/wheelchair.png) |

### Indoors

![Route to a room on floor 2, with the other floors faded](images/indoor.png)

| Walking: stairs | Wheelchair: elevator, accessible door |
|---|---|
| ![Walking route](images/walk-indoor.png) | ![Wheelchair route](images/wheelchair-indoor.png) |

| Room search | "You're inside" prompt |
|---|---|
| ![Room search](images/room-search.png) | ![Inside-building prompt](images/inside-prompt.png) |

## Quick start

Requirements: Python 3.10+ (developed on 3.13). Node 22+ only if you want to run the frontend tests.

```bash
cd server
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn main:app
```

Open http://localhost:8000. The backend serves both the API and the frontend.

The app opens on **Demo University**, a made-up campus with indoor maps for trying the indoor features. Switch campus with the dropdown at the top of the search panel:

| Campus | What it is |
|---|---|
| `demo-university` | Fictional campus: six buildings showing basements, a door up a hill, a stairs-only building, and buildings without interiors |
| `northeastern-boston` | Real Northeastern outdoor data |
| `northeastern-boston-demo` | Northeastern's real data plus **made-up** interiors for three buildings (`sl`, `isec`, `exp`) |

To use a different data folder, set `CAMPUS_DATA=/path/to/data` before starting the server.

### Trying it on a phone

- **Same Wi-Fi, no GPS:** start the server with `--host 0.0.0.0` and open `http://<your-laptop-ip>:8000`. You can set the start by tapping the map.
- **With GPS:** browsers only allow location on `https` pages (or `localhost`). A quick option is a tunnel, e.g. `cloudflared tunnel --url http://localhost:8000`. Note that the tunnel URL is publicly reachable while it runs.

## Tests

```bash
cd server && .venv/bin/pytest   # backend: loader, routing, query layer, API
node --test app/                # frontend helpers (pure logic, no browser)
```

End-to-end tests drive the real app in headless Chromium against a live server (they need internet, since Leaflet loads from a CDN):

```bash
cd server
.venv/bin/playwright install chromium   # once per machine
.venv/bin/pytest tests_e2e
```

The backend tests use two small fake campuses in `server/tests/fixtures/`: `tiny-campus` (outdoor) and `tiny-indoor` (one building, two floors). The data-prep helpers have their own tests: `cd data-prep && .venv/bin/python -m pytest scripts/shared`.

## How it works

```
app/          Frontend: Leaflet + plain JavaScript modules, no build step
  helpers/      pure logic (formatting, request params, floors), unit-tested with node --test
server/       Backend: Python + FastAPI
  loader.py     loads and validates every campus under data/; bad data stops the server
  models.py     the read-only campus data the loader builds
  routing.py    Dijkstra shortest path with pluggable cost functions
  query/        search, GPS snapping, route building, and floor plans
  api.py        thin HTTP layer
data/         One folder per campus: buildings.csv, nodes.csv, edges.csv, pois.csv (+ optional campus.csv)
data-prep/    Offline scripts that produce data/ from raw sources (not used by the app)
```

Some design choices:

- **Buildings, nodes and POIs are separate.** Buildings are polygons only and are never part of the routing graph. Nodes are routable points: entrances, path waypoints, and indoor rooms, corridors, stairs and elevators. POIs are searchable labels attached to nodes.
- **One graph, indoors and out.** Each floor is its own part of the graph, joined by stairs and elevator edges. A door is the same node on both sides, so a route from the street to a room is one shortest-path search.
- **One algorithm, many cost functions.** Walking and wheelchair routing are the same Dijkstra with a different cost function, so new modes don't need a new algorithm. Costs are in seconds: paths are measured in meters and divided by the mode's speed, while stairs and elevators are timed directly.
- **Your GPS point is snapped** to the nearest outdoor path (GPS can't tell floors apart). The map draws the gap between you and the path as a dashed line.

### API

| Endpoint | Returns |
|---|---|
| `GET /campuses` | campus ids, names and map bounds |
| `GET /campuses/{id}/buildings` | building outlines (GeoJSON), their entrances, and their indoor floors |
| `GET /campuses/{id}/buildings/{building_id}/indoor` | a building's schematic floor plans |
| `GET /campuses/{id}/search?q=&building=` | matching buildings and places; with `building`, rooms in that building |
| `GET /campuses/{id}/route?<start>&<destination>&mode=walk\|wheelchair` | the route polyline with floors, distance, time and warnings, or a "no route" reason |

`/route` takes one start (`lat` & `lon`, `from_building`, `from_entrance` or `from_poi`) and one destination (`to_building`, `to_entrance` or `to_poi`). Interactive docs are at http://localhost:8000/docs while the server is running.

## Adding a campus

Create `data/<campus-id>/` (lowercase letters, digits and hyphens) with four CSV files:

```
buildings.csv  building_id, name, polygon_geojson
nodes.csv      node_id, campus_id, building_id, floor, coord_system, x_or_lat, y_or_lon, type, [accessible], [indoor]
edges.csv      from_node, to_node, cost, cost_unit, edge_type, accessible
pois.csv       poi_id, node_id, name, category, building_id, floor, accessible, notes
campus.csv     name    (optional, one row: the display name; otherwise the id is shown)
```

- Nodes with `type=entrance` must have a `building_id`. An entrance's `accessible` says whether the door itself is wheelchair-accessible.
- `floor` is an integer (negative for basements). `indoor` is `True` or `False`; a missing column means every node is outdoors.
- Edges are undirected. `cost_unit` is `meters` for paths and corridors, or `seconds` for stairs and elevators.
- Stairs: one node per floor, joined floor to floor, `edge_type=steps`, `accessible=False`. Elevators: one node per floor, joined between every pair of floors, `edge_type=elevator`.
- `accessible` is `True`, `False`, or empty for unknown. Unknown counts as not accessible for wheelchair routing.

The server validates every campus at startup and refuses to start if any file is invalid, so errors show up immediately with the file and row.

Northeastern's data was produced by the scripts in `data-prep/scripts/northeastern-boston/` (they need their own venv with `data-prep/requirements.txt`). The scripts read raw GeoJSON from `data-prep/raw/northeastern-boston/`, which was downloaded manually; see [Data sources](#data-sources). The two demo campuses are generated by `data-prep/scripts/demo-university/generate.py` and `data-prep/scripts/northeastern-boston-demo/generate.py`, using the shared floor-plan builder in `data-prep/scripts/shared/`.

## Known limitations:

- **Indoor maps are schematic and made up.** No real interior data is loaded yet; the floor plans are corridors and room points, not walls.
- **Floor names are generic** (G, B1, 1, 2, …).
- **Route lines are straight between path nodes**, so they can cut corners on curved paths. Distances are still exact.
- **Map tiles come from OpenStreetMap's public tile server**, which is fine for development but not for a public deployment.

## Data sources

- Sidewalk and footpath network: © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, available under the Open Database License (ODbL), fetched with [OSMnx](https://github.com/gboeing/osmnx) (walkable ways plus shared-use paths; last fetched November 2026).
- Northeastern accessible entrances and building outlines: Northeastern University's public ArcGIS FeatureServer (org `S8KZ4xiwVgqpYP63`), from the layers `AccessibleEntrance` (82 points) and `Boston_Buildings_(Internal)_view` (114 polygons, filtered to the 104 Boston-campus buildings with `Site_ID == "BO"`). Downloaded as GeoJSON in October 2026. This data belongs to Northeastern.
- Indoor floor plans in `demo-university` and `northeastern-boston-demo` are generated mock data, not real buildings' interiors.
- Map display: [Leaflet](https://leafletjs.com/), with OpenStreetMap tiles.


## License

The OpenStreetMap-derived data in `data/` remains under the [ODbL](https://opendatacommons.org/licenses/odbl/). Northeastern's entrance and building data belongs to Northeastern University and isn't covered by this project's license.
