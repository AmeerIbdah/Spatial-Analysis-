from pathlib import Path
import geopandas as gpd

for name in ["buildings","waste_points","roads","dump_sites"]:
    path=Path("data/processed")/f"{name}.geojson"
    if not path.exists(): print(f"{name}: MISSING"); continue
    gdf=gpd.read_file(path)
    print(f"{name}: {len(gdf)} features | CRS={gdf.crs} | empty geometries={int(gdf.geometry.is_empty.sum())}")
