
import json
import time
from pathlib import Path

import requests
import geopandas as gpd

OUT = Path("data/processed")
OUT.mkdir(parents=True, exist_ok=True)

URL = "https://service.ramallah-gis.ps/arcgis/rest/services/GEOMOLG/LANDUSE/MapServer/0/query"


def query(params):
    r = requests.get(URL, params=params, timeout=120)
    r.raise_for_status()
    data = r.json()

    if "error" in data:
        raise RuntimeError(data["error"])

    return data


ids = sorted(query({
    "where": "1=1",
    "returnIdsOnly": "true",
    "f": "json"
})["objectIds"])

print("Total features:", len(ids))

features = []
batch_size = 50

for i in range(0, len(ids), batch_size):
    batch = ids[i:i + batch_size]

    data = query({
        "objectIds": ",".join(map(str, batch)),
        "outFields": "*",
        "returnGeometry": "true",
        "f": "json"
    })

    page = data["features"]
    received = {f["attributes"]["OBJECTID"] for f in page}

    if received != set(batch) or len(page) != len(batch):
        raise RuntimeError("Incomplete batch")

    features.extend(page)

    print(f"Downloaded: {len(features)}/{len(ids)}")
    time.sleep(0.5)

data["features"] = features

raw = OUT / "landuse_esri.json"
raw.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

gdf = gpd.read_file(raw)

if gdf.crs is None:
    gdf = gdf.set_crs("EPSG:28191")

if len(gdf) != len(ids) or gdf.geometry.isna().any():
    raise RuntimeError("Invalid or missing features")

gdf = gdf.to_crs("EPSG:4326")
gdf.to_file(OUT / "landuse.geojson", driver="GeoJSON")

metadata = {
    "source": URL,
    "count": len(gdf),
    "downloaded_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    "plan_version": "Not verified"
}

(OUT / "landuse_metadata.json").write_text(
    json.dumps(metadata, indent=2), encoding="utf-8"
)

print("Land Use download completed successfully!")
