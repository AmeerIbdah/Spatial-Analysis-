
import os
from pathlib import Path

import geopandas as gpd
from sqlalchemy import create_engine, text

DATA = Path("data/processed")

URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://gis_user:change_this_password@127.0.0.1:15433/smart_waste"
)
LAYERS = {
    "buildings": DATA / "ramallah/buildings.geojson",
    "roads": DATA / "ramallah/roads.geojson",
    "waste_points": DATA / "ramallah/waste_points.geojson",
    "ramallah_boundary": DATA / "ramallah_boundary.geojson",
    "dump_sites": DATA / "dump_sites.geojson"
}


def main():
    engine = create_engine(URL)

    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS postgis"))

    for name, path in LAYERS.items():
        if not path.exists():
            raise FileNotFoundError(path)

    for name, path in LAYERS.items():

        gdf = gpd.read_file(path)

        if gdf.crs is None:
            gdf = gdf.set_crs("EPSG:4326")

        gdf = gdf.to_crs("EPSG:28191")

        if "id" not in gdf.columns:
            gdf = gdf.reset_index().rename(columns={"index": "id"})

        gdf = gdf.rename_geometry("geom")

        gdf.to_postgis(
            name, engine,
            if_exists="replace",
            index=False
        )

        with engine.begin() as conn:
            conn.execute(text(
                f'CREATE INDEX IF NOT EXISTS "{name}_geom_gix" '
                f'ON "{name}" USING GIST (geom)'
            ))
            conn.execute(text(f'ANALYZE "{name}"'))

        print(f"Loaded {len(gdf)} rows into {name}")

    print("PostGIS import completed successfully!")


if __name__ == "__main__":
    main()
