-- Run after scripts/load_postgis.py. All geometries should be EPSG:28191 (metres).
CREATE INDEX IF NOT EXISTS buildings_geom_gix ON buildings USING GIST (geom);
CREATE INDEX IF NOT EXISTS waste_points_geom_gix ON waste_points USING GIST (geom);
CREATE INDEX IF NOT EXISTS roads_geom_gix ON roads USING GIST (geom);
ANALYZE buildings;
ANALYZE waste_points;

-- Count buildings within 200m of a mapped waste point.
SELECT
  COUNT(*) FILTER (WHERE EXISTS (
    SELECT 1 FROM waste_points w
    WHERE ST_DWithin(ST_PointOnSurface(b.geom), w.geom, 200)
  )) AS covered_buildings,
  COUNT(*) FILTER (WHERE NOT EXISTS (
    SELECT 1 FROM waste_points w
    WHERE ST_DWithin(ST_PointOnSurface(b.geom), w.geom, 200)
  )) AS uncovered_buildings
FROM buildings b;

-- Nearest waste point distance for each building.
SELECT b.id, MIN(ST_Distance(ST_PointOnSurface(b.geom), w.geom)) AS nearest_distance_m
FROM buildings b CROSS JOIN waste_points w GROUP BY b.id;

-- Cluster uncovered building representative points for preliminary candidate areas.
WITH uncovered AS (
  SELECT ST_PointOnSurface(b.geom) AS geom
  FROM buildings b
  WHERE NOT EXISTS (
    SELECT 1 FROM waste_points w
    WHERE ST_DWithin(ST_PointOnSurface(b.geom), w.geom, 200)
  )
)
SELECT ST_ClusterDBSCAN(geom, eps := 150, minpoints := 1) OVER () AS cluster_id,
       COUNT(*) AS buildings_count, ST_Centroid(ST_Collect(geom)) AS candidate_geom
FROM uncovered GROUP BY cluster_id;
