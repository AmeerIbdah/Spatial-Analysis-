
import json
import osmium
from pathlib import Path
from shapely.geometry import Point, LineString, Polygon, box, mapping

OUT = Path("data/processed")
OUT.mkdir(parents=True, exist_ok=True)

AREA = box(35.140, 31.870, 35.220, 31.950)
WASTE = {"waste_basket", "waste_disposal", "recycling"}

layers = {
    "buildings": [],
    "roads": [],
    "waste_points": []
}


def add_feature(name, geom, obj, osm_type):
    if geom.is_empty or not geom.intersects(AREA):
        return

    props = dict(obj.tags)
    props["osm_id"] = obj.id
    props["osm_type"] = osm_type

    layers[name].append({
        "type": "Feature",
        "geometry": mapping(geom),
        "properties": props
    })


class OSMHandler(osmium.SimpleHandler):

    def node(self, n):
        if n.tags.get("amenity") in WASTE:
            if n.location.valid():
                add_feature(
                    "waste_points", Point(n.lon, n.lat), n, "node"
                )

    def way(self, w):
        tags = w.tags

        if not any(k in tags for k in ["building", "highway", "amenity"]):
            return

        if not all(n.location.valid() for n in w.nodes):
            return

        coords = [(n.lon, n.lat) for n in w.nodes]

        if len(coords) < 2:
            return

        if tags.get("amenity") in WASTE:
            geom = LineString(coords).centroid
            add_feature("waste_points", geom, w, "way")

        if "highway" in tags:
            add_feature("roads", LineString(coords), w, "way")

        if "building" in tags and len(coords) >= 4:
            if coords[0] == coords[-1]:
                add_feature("buildings", Polygon(coords), w, "way")


print("Reading local OSM file...", flush=True)

handler = OSMHandler()
handler.apply_file("data/raw/region.osm.pbf", locations=True)

if not layers["buildings"] or not layers["roads"]:
    raise RuntimeError("Buildings or roads layer is empty")

for name, features in layers.items():
    data = {"type": "FeatureCollection", "features": features}

    (OUT / f"{name}.geojson").write_text(
        json.dumps(data, ensure_ascii=False), encoding="utf-8"
    )

    print(f"{name}: {len(features)} features")

meta = {
    "source": "Geofabrik - OpenStreetMap",
    "file": "data/raw/region.osm.pbf",
    "bbox": [35.140, 31.870, 35.220, 31.950],
    "counts": {k: len(v) for k, v in layers.items()},
    "attribution": "© OpenStreetMap contributors",
    "warning": "OSM data may be incomplete. Relations not extracted."
}

(OUT / "osm_source_metadata.json").write_text(
    json.dumps(meta, indent=2), encoding="utf-8"
)

print("EXTRACTION COMPLETED SUCCESSFULLY!")
