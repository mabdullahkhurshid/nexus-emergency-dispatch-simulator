"""One-off tool: download central Lahore from OpenStreetMap into NEXUS JSON.

Run once while developing (needs internet and ``pip install osmnx``):

    python tools/fetch_osm.py

It queries the free Overpass API (no key) via OSMnx (Boeing, 2017), keeps the
main road network, projects it to metres (UTM zone 43N), keeps the largest
strongly connected part (so every junction can reach every other), snaps real
hospitals, fire stations and police stations to the nearest junction, and
writes ``src/nexus/data/lahore.json``. The application itself never imports
OSMnx and never goes online.

Map data (c) OpenStreetMap contributors, available under the ODbL 1.0.
"""

from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path

import osmnx as ox

# Central Lahore: Walled City and Ravi in the north, Gulberg and Model Town in the south.
NORTH, SOUTH, EAST, WEST = 31.590, 31.470, 74.400, 74.270
ROAD_FILTER = (
    '["highway"~"motorway|motorway_link|trunk|trunk_link|primary|primary_link|'
    'secondary|secondary_link|tertiary|tertiary_link"]'
)
CLASS_OF = {
    "motorway": "arterial",
    "trunk": "arterial",
    "primary": "arterial",
    "secondary": "collector",
}
STATION_TARGETS = {"hospital": 4, "fire_station": 3, "police": 5}
STATION_KIND = {"hospital": "hospital", "fire_station": "fire_station", "police": "police_station"}
PREFIX = {"hospital": "H", "fire_station": "FS", "police": "PS"}
OUT = Path(__file__).resolve().parents[1] / "src" / "nexus" / "data" / "lahore.json"


def road_class(highway: object) -> str:
    """Map an OSM highway tag (string or list) to arterial / collector / local."""
    tags = highway if isinstance(highway, list) else [highway]
    classes = [CLASS_OF.get(str(t).replace("_link", ""), "local") for t in tags]
    for best in ("arterial", "collector"):
        if best in classes:
            return best
    return "local"


def first_name(value: object) -> str:
    """Return a road or place name (OSM may store a list)."""
    if isinstance(value, list):
        value = value[0] if value else ""
    return "" if value is None or (isinstance(value, float) and math.isnan(value)) else str(value)


def spread_pick(candidates: list[tuple[str, int, float, float]], count: int) -> list:
    """Choose ``count`` places spread across the city (farthest-point sampling)."""
    if len(candidates) <= count:
        return candidates
    chosen = [min(candidates, key=lambda c: (c[2] + c[3], c[0]))]
    while len(chosen) < count:
        chosen.append(
            max(
                (c for c in candidates if c not in chosen),
                key=lambda c: min(math.hypot(c[2] - o[2], c[3] - o[3]) for o in chosen),
            )
        )
    return chosen


def main() -> int:
    ox.settings.use_cache = True
    ox.settings.log_console = False
    ox.settings.requests_timeout = 300
    # A public mirror can be chosen if the main Overpass server is busy.
    endpoint = os.environ.get("OVERPASS_URL")
    if endpoint:
        ox.settings.overpass_url = endpoint
    bbox = (WEST, SOUTH, EAST, NORTH)
    print("Downloading road network ...")
    graph = ox.graph_from_bbox(bbox, custom_filter=ROAD_FILTER, simplify=True, retain_all=False)
    graph = ox.truncate.largest_component(graph, strongly=True)
    graph = ox.project_graph(graph)
    print(f"  {graph.number_of_nodes()} junctions, {graph.number_of_edges()} directed roads")

    xs = [d["x"] for _, d in graph.nodes(data=True)]
    ys = [d["y"] for _, d in graph.nodes(data=True)]
    x0, y0 = min(xs), min(ys)
    ids = {osm_id: i for i, osm_id in enumerate(sorted(graph.nodes))}
    nodes = [
        [ids[n], round(d["x"] - x0, 2), round(d["y"] - y0, 2)] for n, d in graph.nodes(data=True)
    ]
    coords = {ids[n]: (d["x"], d["y"]) for n, d in graph.nodes(data=True)}

    best: dict[tuple[int, int], list] = {}
    for u, v, data in graph.edges(data=True):
        a, b = ids[u], ids[v]
        if a == b:
            continue
        chord = math.dist(coords[a], coords[b])
        length = max(float(data.get("length", chord)), chord, 1.0)  # never shorter than straight
        row = [
            a,
            b,
            round(length, 2),
            road_class(data.get("highway")),
            True,
            first_name(data.get("name")),
        ]
        if (a, b) not in best or length < best[(a, b)][2]:
            best[(a, b)] = row
    roads = sorted(best.values())
    road_names: dict[int, str] = {}
    for row in roads:  # a name for each junction, used to tell same-named stations apart
        name = row[5]
        if name and (row[0] not in road_names or not road_names[row[0]].isascii()):
            road_names[row[0]] = name  # prefer a Latin-script name, as the UI is in English

    print("Downloading emergency services ...")
    features = ox.features_from_bbox(bbox, tags={"amenity": list(STATION_TARGETS)})
    features = features.to_crs(graph.graph["crs"])
    stations = []
    for amenity, target in STATION_TARGETS.items():
        subset = features[features["amenity"] == amenity]
        candidates = []
        for _, row in subset.iterrows():
            name = first_name(row.get("name:en")) or first_name(row.get("name"))
            if not name:
                continue
            point = row.geometry.centroid
            node = ids[ox.distance.nearest_nodes(graph, point.x, point.y)]
            candidates.append((name, node, point.x, point.y))
        # One entry per junction (a site is often mapped twice, as a point and an outline).
        unique = {c[1]: c for c in candidates}.values()
        picked = spread_pick(sorted(unique), target)
        names = [c[0] for c in picked]
        for i, (name, node, _x, _y) in enumerate(picked, start=1):
            if names.count(name) > 1:  # e.g. every Rescue 1122 station has the same name
                street = road_names.get(node)
                name = f"{name} ({street})" if street else f"{name} {i}"
            stations.append([f"{PREFIX[amenity]}{i}", name, STATION_KIND[amenity], node])
        print(f"  {amenity}: {len(candidates)} found, {len(picked)} used")

    data = {
        "name": "Lahore (central)",
        "attribution": "Map data © OpenStreetMap contributors, ODbL 1.0",
        "source": {"bbox": [WEST, SOUTH, EAST, NORTH], "filter": ROAD_FILTER},
        "nodes": sorted(nodes),
        "roads": roads,
        "stations": stations,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Wrote {OUT} ({OUT.stat().st_size / 1024:.0f} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
