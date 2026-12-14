"""Idempotent startup. Preserve existing tables; import missing ones from supplied files."""
import os
from pathlib import Path
import geopandas as gpd
import pandas as pd
from sqlalchemy import create_engine, text, inspect
from .config import DATA_DIR

LAYERS = {n: DATA_DIR / 'ramallah' / f'{n}.geojson' for n in ('buildings','roads','waste_points','landuse')}
LAYERS.update({n: DATA_DIR / f'{n}.geojson' for n in ('ramallah_boundary','dump_sites')})

def main():
    engine = create_engine(os.environ['DATABASE_URL'])
    with engine.begin() as c:
        c.execute(text('CREATE EXTENSION IF NOT EXISTS postgis'))
    for name, path in LAYERS.items():
        if not inspect(engine).has_table(name):
            g = gpd.read_file(path).to_crs(28191)
            if 'id' not in g: g.insert(0,'id',range(len(g)))
            g.rename_geometry('geom').to_postgis(name,engine,index=False,if_exists='fail')
        with engine.begin() as c:
            n, bad = c.execute(text(f'SELECT count(*), count(*) FILTER (WHERE geom IS NULL OR ST_IsEmpty(geom) OR ST_SRID(geom)<>28191 OR NOT ST_IsValid(geom)) FROM {name}')).one()
            if bad or not n: raise RuntimeError(f'{name}: {n} rows, {bad} invalid')
            # Existing imported tables are preserved, including their indexes.
            c.execute(text(f'CREATE INDEX IF NOT EXISTS "{name}_geom_gix" ON "{name}" USING GIST(geom)'))
            c.execute(text(f'ANALYZE {name}'))
        print(f'{name}: {n} rows verified',flush=True)
    if not inspect(engine).has_table('pcbs_population'):
        pd.read_csv(DATA_DIR/'pcbs_population.csv',dtype={'locality_code':str}).to_sql('pcbs_population',engine,index=False,if_exists='fail')
    if not inspect(engine).has_table("pcbs_census"):
        pd.read_csv(DATA_DIR/"pcbs_census.csv",dtype={"locality_code":str}).to_sql("pcbs_census",engine,index=False,if_exists="fail")
    with engine.begin() as c:
        c.execute(text('''CREATE TABLE IF NOT EXISTS geography_crosswalk (pcbs_code text PRIMARY KEY, boundary_code text NOT NULL, locality_name text, identity_status text, geometry_status text, source_url text)'''))
        c.execute(text('''INSERT INTO geography_crosswalk VALUES ('301810','12301810','Ramallah','identity matched by published codes and name','geometry equivalence unverified','https://microdata.pcbs.gov.ps/PCBS-Metadata-en-v5.2/index.php/catalog/726/variable/F1/V31?name=D04') ON CONFLICT (pcbs_code) DO NOTHING'''))
        if not inspect(c).has_table('building_density') and 'building_density' not in inspect(c).get_view_names():
            c.execute(text('''CREATE VIEW building_density AS WITH pts AS (SELECT ST_PointOnSurface(geom) p FROM buildings), counts AS (SELECT FLOOR(ST_X(p)/250)::int grid_x,FLOOR(ST_Y(p)/250)::int grid_y,COUNT(*) building_count FROM pts GROUP BY 1,2) SELECT ROW_NUMBER() OVER (ORDER BY grid_x,grid_y) id,grid_x,grid_y,building_count,ST_MakeEnvelope(grid_x*250,grid_y*250,(grid_x+1)*250,(grid_y+1)*250,28191)::geometry(Polygon,28191) geom FROM counts'''))
        c.execute(text('''CREATE OR REPLACE VIEW waste_landuse AS SELECT *, CASE
          WHEN NULLIF(BTRIM("LAND_USE_TXT"),'') IS NULL THEN 'unknown'
          WHEN REPLACE("LAND_USE_TXT",'ـ','') ~ 'متعدد|مختلط|سكن.*تجاري|تجاري.*سكن|مكاتب.*سكن|سكن.*مكاتب' THEN 'mixed_review'
          WHEN REPLACE("LAND_USE_TXT",'ـ','') ~ 'سكن|فلل|شقق' AND "LAND_USE_TXT" NOT LIKE '%لا يسمح%' THEN 'residential'
          WHEN REPLACE("LAND_USE_TXT",'ـ','') ~ 'تجاري|معارض|مكاتب' THEN 'commercial'
          WHEN "LAND_USE_TXT" ~ 'صناع|حرف' THEN 'industrial'
          WHEN "LAND_USE_TXT" ~ 'خضراء|حديق|ساحات|ساحة' THEN 'open_space'
          WHEN "LAND_USE_TXT" ~ 'طرق|طريق|ممر|مواصلات|مواقف' THEN 'transport'
          ELSE 'other_review' END AS planning_group FROM landuse'''))
    print('Database ready',flush=True)

if __name__=='__main__': main()
