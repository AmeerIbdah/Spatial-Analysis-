
import json
import time
from pathlib import Path

import requests
from shapely.geometry import Point, LineString, Polygon, mapping

OUT = Path("data/processed")
OUT.mkdir(parents=True, exist_ok=True)

SOUTH, WEST, NORTH, EAST = 31.870, 35.140, 31.950, 35.220
BBOX = f"{SOUTH},{WEST},{NORTH},{EAST}"

ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter"
]

QUERIES = {
    "waste_points": f"""
        node["amenity"~"^(waste_basket|waste_disposal|recycling)$"]({BBOX});
        way["amenity"~"^(waste_basket|waste_disposal|recycling)$"]({BBOX});
    """,
    "roads": f'way["highway"]({BBOX});',
    "buildings": f'way["building"]({BBOX});'
}


def get_data(name, query):
    print(f"Downloading {name}...", flush=True)
    query = f"[out:json][timeout:180];({query});out body geom;"

    for endpoint in ENDPOINTS:
        try:
            r = requests.post(
                endpoint,
                data={"data": query},
                timeout=240
            )
            r.raise_for_status()
            data = r.json()

            if "elements" not in data or data.get("remark"):
                raise RuntimeError("Incomplete Overpass response")

            return data["elements"]

        except Exception as e:
            print(f"Server failed: {e}")
            time.sleep(5)

    raise RuntimeError(f"Failed to download {name}")


def convert(elements, name):
    features = []

    for el in elements:
        tags = el.get("tags", {})
        props = {"osm_id": el["id"], "osm_type": el["type"], **tags}

        if el["type"] == "node":
            geom = Point(el["lon"], el["lat"])

        elif el.get("geometry"):
            coords = [(p["lon"], p["lat"]) for p in el["geometry"]]

            if name == "waste_points":
                if not coords:
                    continue
                geom = Point(
                    sum(x for x, y in coords) / len(coords),
                    sum(y for x, y in coords) / len(coords)
                )

            elif name == "roads" and len(coords) >= 2:
                geom = LineString(coords)

            elif name == "buildings" and len(coords) >= 4:
                geom = Polygon(coords)

            else:
                continue
        else:
            continue

        features.append({
            "type": "Feature",
            "geometry": mapping(geom),
            "properties": props
        })

    return features


def main():
    layers = {}

    for name, query in QUERIES.items():
        layers[name] = convert(get_data(name, query), name)
        print(f"{name}: {len(layers[name])} features")
        time.sleep(3)

    if not layers["buildings"] or not layers["roads"]:
        raise RuntimeError("Essential layers are empty")

    for name, features in layers.items():
        data = {"type": "FeatureCollection", "features": features}
        (OUT / f"{name}.geojson").write_text(
            json.dumps(data, ensure_ascii=False), encoding="utf-8"
        )

    meta = {
        "source": "OpenStreetMap contributors via Overpass API",
        "downloaded_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "bbox": {"south": SOUTH, "west": WEST, "north": NORTH, "east": EAST},
        "counts": {name: len(items) for name, items in layers.items()},
        "warning": "Approximate study area. Waste points may be incomplete.",
        "attribution": "© OpenStreetMap contributors"
    }

    (OUT / "osm_source_metadata.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    print("DOWNLOAD COMPLETED SUCCESSFULLY")


if __name__ == "__main__":
    main()
