
from pathlib import Path
import geopandas as gpd

DATA = Path("data/processed")
OUTPUT = DATA / "ramallah"
OUTPUT.mkdir(parents=True, exist_ok=True)

boundary = gpd.read_file(
    DATA / "ramallah_boundary.geojson"
).to_crs("EPSG:28191")

boundary = boundary[boundary.geometry.notna()].copy()
boundary.geometry = boundary.geometry.make_valid()

if boundary.empty:
    raise ValueError("Ramallah boundary is empty")

print("Ramallah study area:",
      round(boundary.geometry.union_all().area / 1000000, 2),
      "km2")

layers = ["buildings", "roads", "waste_points", "landuse"]

for name in layers:
    layer = gpd.read_file(
        DATA / f"{name}.geojson"
    ).to_crs("EPSG:28191")

    layer = layer[layer.geometry.notna()].copy()
    layer.geometry = layer.geometry.make_valid()

    before = len(layer)

    clipped = gpd.clip(layer, boundary)

    clipped = clipped[
        ~clipped.geometry.is_empty
    ]

    clipped = clipped.to_crs("EPSG:4326")

    clipped.to_file(
        OUTPUT / f"{name}.geojson",
        driver="GeoJSON"
    )

    print(f"{name}: {before} -> {len(clipped)}")

print("Clipping completed successfully!")
