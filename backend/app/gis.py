"""Read-only PostGIS analysis. All measurement uses EPSG:28191."""
import os, json, math
from functools import lru_cache
from sqlalchemy import create_engine, text

LAYERS = {'buildings':'OSM/Geofabrik','roads':'OSM/Geofabrik','waste_points':'OSM/Geofabrik','dump_sites':'Ramallah Municipality (unclipped reference)','ramallah_boundary':'UNDP locality boundary','landuse':'GeoMOLG via Ramallah GIS','building_density':'Derived 250 m building grid'}
NOTICE='قرب هندسي من نقاط OSM المسجلة فقط؛ لا يمثل التغطية البلدية الفعلية. النقطة المسجلة سلة صغيرة.'
EMPTY={'type':'FeatureCollection','features':[]}

@lru_cache(maxsize=1)
def engine():
    return create_engine(os.environ['DATABASE_URL'],pool_pre_ping=True)

def rows(sql, **params):
    with engine().connect() as c:
        c.execute(text('SET TRANSACTION READ ONLY'))
        c.execute(text("SET LOCAL statement_timeout = '60s'"))
        c.execute(text("SET LOCAL jit = off"))
        return [dict(r) for r in c.execute(text(sql),params).mappings()]

def fc(items):
    return {'type':'FeatureCollection','features':[{'type':'Feature','geometry':json.loads(r['geometry']) if isinstance(r['geometry'],str) else r['geometry'],'properties':{k:v for k,v in r.items() if k!='geometry'}} for r in items if r.get('geometry')]}

def radius_check(r):
    r=float(r)
    if not math.isfinite(r) or not 1<=r<=3000: raise ValueError('المسافة بين 1 و3000 متر')
    return r

def study_sql(area=None):
    if area is None: return 'SELECT ST_Union(geom) geom FROM ramallah_boundary',{}
    if area.get('type') not in ('Polygon','MultiPolygon'): raise ValueError('اختر مضلعاً صالحاً')
    from shapely.geometry import shape
    g=shape(area)
    if not g.is_valid or g.is_empty or not all(math.isfinite(x) for x in g.bounds) or not (-180<=g.bounds[0]<=g.bounds[2]<=180 and -90<=g.bounds[1]<=g.bounds[3]<=90): raise ValueError('حدود غير صالحة')
    return 'SELECT ST_Intersection(ST_Union(geom),ST_Transform(ST_SetSRID(ST_GeomFromGeoJSON(:area),4326),28191)) geom FROM ramallah_boundary',{'area':json.dumps(area)}

def study_area(area=None):
    s,p=study_sql(area)
    r=rows(f'SELECT ST_Area(geom) area_m2, ST_AsGeoJSON(ST_Transform(geom,4326)) geometry FROM ({s}) a',**p)[0]
    return {'area_m2':round(r['area_m2'],2),'area_km2':round(r['area_m2']/1e6,2),'geojson':fc([r]),'source':LAYERS['ramallah_boundary'],'notice':'حدود UNDP وليست حدوداً بلدية قانونية مؤكدة.'}

def data_status():
    layers={}
    for n,source in LAYERS.items():
        rr=rows(f'SELECT COUNT(*) n FROM {n}')[0]
        layers[n]={'available':True,'count':rr['n'],'mode':'REAL','source':source}
    from .config import DATA_DIR
    catalogue=DATA_DIR/'layer_catalogue.json'
    if catalogue.exists():
        for name,metadata in json.loads(catalogue.read_text(encoding='utf-8')).items():
            if name in layers: layers[name].update(metadata)
    return {'mode':'REAL','layers':layers,'notice':NOTICE}

def layer_geojson(layer_name):
    if layer_name not in LAYERS: raise ValueError('طبقة غير مدعومة')
    extra={'landuse':', "LAND_USE_TXT" designation','roads':', highway','waste_points':', amenity','building_density':', building_count, grid_x, grid_y'}.get(layer_name,'')
    rr=rows(f'SELECT ST_AsGeoJSON(ST_Transform(geom,4326)) geometry{extra} FROM {layer_name}')
    return {'count':len(rr),'data_mode':'REAL','source':LAYERS[layer_name],'geojson':fc(rr)}

def coverage_analysis(radius_m=200,area=None):
    r=radius_check(radius_m); s,p=study_sql(area)
    rr=rows(f'''WITH a AS ({s}) SELECT b.id, ST_AsGeoJSON(ST_Transform(ST_Intersection(b.geom,a.geom),4326)) geometry,
        d.distance_m nearest_m, EXISTS(SELECT 1 FROM waste_points w WHERE ST_Intersects(b.geom,ST_Buffer(w.geom,:r))) covered
        FROM buildings b CROSS JOIN a CROSS JOIN LATERAL (SELECT MIN(ST_Distance(b.geom,w.geom)) distance_m FROM waste_points w) d
        WHERE ST_Area(a.geom)>0 AND ST_Intersects(b.geom,a.geom)''',r=r,**p)
    n=len(rr); covered=sum(x['covered'] for x in rr); distances=[x['nearest_m'] for x in rr if x['nearest_m'] is not None]
    if not distances and n: raise ValueError('لا توجد نقاط نفايات مسجلة لحساب القرب')
    buffer=rows(f'''WITH a AS ({s}) SELECT ST_AsGeoJSON(ST_Transform(ST_Intersection(a.geom,ST_Union(ST_Buffer(w.geom,:r))),4326)) geometry FROM a CROSS JOIN waste_points w GROUP BY a.geom''',r=r,**p)
    return {'engine':'PostGIS','radius_m':r,'total_buildings':n,'covered_buildings':covered,'uncovered_buildings':n-covered,'coverage_percent':round(100*covered/n,2) if n else None,'average_nearest_distance_m':round(sum(distances)/len(distances),1) if distances else None,'coverage_geojson':fc(rr),'waste_geojson':layer_geojson('waste_points')['geojson'],'buffer_geojson':fc(buffer),'data_mode':'REAL','notice':NOTICE,'source':'OSM / Geofabrik','method':'Building footprint intersects polygon buffer; straight-line minimum distance.'}

def landuse_summary(area=None):
    s,p=study_sql(area)
    rr=rows(f'''WITH a AS ({s}), parts AS (SELECT COALESCE(NULLIF(BTRIM(l."LAND_USE_TXT"),''),'غير مصنف') designation, ST_CollectionExtract(ST_Intersection(l.geom,a.geom),3) geom FROM landuse l CROSS JOIN a WHERE ST_Intersects(l.geom,a.geom)), grouped AS (SELECT designation,COUNT(*) feature_count,ST_Union(geom) geom FROM parts GROUP BY designation) SELECT designation,feature_count,ROUND((ST_Area(geom)/1000)::numeric,2)::float area_dunums,ROUND((100*ST_Area(geom)/NULLIF((SELECT ST_Area(geom) FROM a),0))::numeric,2)::float percentage , ST_AsGeoJSON(ST_Transform(geom,4326)) geometry FROM grouped ORDER BY area_dunums DESC''',**p)
    totals=rows(f'''WITH a AS ({s}), u AS (SELECT ST_Union(ST_CollectionExtract(ST_Intersection(l.geom,a.geom),3)) geom FROM landuse l CROSS JOIN a WHERE ST_Intersects(l.geom,a.geom)) SELECT ST_Area(a.geom) area_m2,COALESCE(ST_Area(u.geom),0) covered_m2 FROM a CROSS JOIN u''',**p)[0]
    a=totals['area_m2']; c=totals['covered_m2']; return {'rows':[{k:v for k,v in x.items() if k!='geometry'} for x in rr],'geojson':fc(rr),'coverage_percentage':round(c/a*100,2) if a else None,'unmapped_m2':round(max(0,a-c),2),'source':LAYERS['landuse'],'notice':'التصنيفات تخطيطية وليست استعمالاً فعلياً؛ قد تتداخل الفئات. إصدار المخطط وشروط إعادة الاستخدام غير متحقق منها.'}

def landuse_at(lat,lon):
    lat,lon=float(lat),float(lon)
    if not (-90<=lat<=90 and -180<=lon<=180): raise ValueError('إحداثيات غير صالحة')
    rr=rows('''WITH p AS (SELECT ST_Transform(ST_SetSRID(ST_MakePoint(:lon,:lat),4326),28191) geom) SELECT DISTINCT l."LAND_USE_TXT" designation,l.planning_group FROM waste_landuse l CROSS JOIN p WHERE ST_Covers(ST_CollectionExtract(l.geom,3),p.geom)''',lat=lat,lon=lon)
    return {'rows':rr,'lat':lat,'lon':lon,'source':LAYERS['landuse'],'notice':'لا توجد نتيجة خارج التغطية؛ وجود تصنيف ليس تصريحاً قانونياً بالتركيب.'}

def population(year=2026,locality='Ramallah',area=None):
    if str(locality).strip().lower() not in ('ramallah','رام الله','301810','12301810') or area is not None:
        return {'rows':[],'notice':'الإسقاط متاح لتجمع رام الله فقط، وليس للمضلع المختار أو الأحياء.'}
    rr=rows('''SELECT p.locality_code,p.locality_name,p.year,p.population,p.unit,p.data_type,p.source_title,p.source_url,p.publication_date,c.boundary_code,c.geometry_status FROM pcbs_population p JOIN geography_crosswalk c ON p.locality_code::text=c.pcbs_code WHERE p.year=:year''',year=int(year))
    return {'rows':rr,'notice':'إسقاط سكاني منشور 2021؛ لا يمثل تعداداً فعلياً ولا يوزع على الأحياء. تطابق هندسة الحدود غير متحقق.'}

def nearest_road(lat,lon):
    rr=rows('''WITH p AS (SELECT ST_Transform(ST_SetSRID(ST_MakePoint(:lon,:lat),4326),28191) geom) SELECT ROUND(ST_Distance(p.geom,r.geom)::numeric,2)::float distance_m,r.highway,ST_AsGeoJSON(ST_Transform(ST_ClosestPoint(r.geom,p.geom),4326)) geometry FROM roads r CROSS JOIN p WHERE EXISTS(SELECT 1 FROM ramallah_boundary b WHERE ST_Covers(b.geom,p.geom)) ORDER BY r.geom <-> p.geom LIMIT 1''',lat=float(lat),lon=float(lon))
    return {'rows':[{k:v for k,v in x.items() if k!='geometry'} for x in rr],'geojson':fc(rr),'source':LAYERS['roads'],'notice':'مسافة مستقيمة إلى أقرب عنصر طريق مسجل؛ لا تعني إمكانية سير الشاحنة.'}

def suitability_analysis(radius_m=200,area=None,limit=10):
    # Candidate is an investigation point inside a known residential/commercial polygon,
    # near a mapped vehicle road, outside mapped building footprints. No bin completeness assumed.
    r=radius_check(radius_m); s,p=study_sql(area); limit=max(1,min(int(limit),30))
    rr=rows(f'''WITH a AS MATERIALIZED ({s}),
    grid AS MATERIALIZED (SELECT d.*,ST_Intersection(d.geom,a.geom) cell FROM building_density d CROSS JOIN a WHERE ST_Intersects(d.geom,a.geom)),
    eligible_roads AS NOT MATERIALIZED (SELECT geom FROM roads WHERE highway IN ('residential','unclassified','tertiary','secondary','secondary_link','primary','primary_link','tertiary_link','service') AND COALESCE(access,'') NOT IN ('private','no')),
    top_cells AS MATERIALIZED (SELECT * FROM grid WHERE ST_Area(cell)>0 ORDER BY building_count DESC,grid_x,grid_y LIMIT 80),
    feasible AS MATERIALIZED (
      SELECT g.grid_x,g.grid_y,g.building_count,g.cell,
        ST_CollectionExtract(ST_Difference(ST_Intersection(g.cell,rb.geom),COALESCE(bb.geom,ST_GeomFromText('POLYGON EMPTY',28191))),3) geom
      FROM top_cells g
      CROSS JOIN LATERAL (SELECT ST_Union(ST_Buffer(r.geom,30)) geom FROM eligible_roads r WHERE ST_DWithin(r.geom,g.cell,30)) rb
      CROSS JOIN LATERAL (SELECT ST_Union(ST_Buffer(b.geom,2)) geom FROM buildings b WHERE ST_DWithin(b.geom,g.cell,2)) bb
      WHERE rb.geom IS NOT NULL),
    options AS MATERIALIZED (
      SELECT g.grid_x,g.grid_y,g.building_count,l."LAND_USE_TXT" designation,l.planning_group,
        ST_PointOnSurface(ST_CollectionExtract(ST_Intersection(l.geom,g.geom),3)) pt
      FROM feasible g JOIN waste_landuse l ON ST_Intersects(g.geom,l.geom)
      WHERE NOT ST_IsEmpty(g.geom) AND l.planning_group IN ('residential','commercial')),
    nonempty AS MATERIALIZED (SELECT * FROM options WHERE pt IS NOT NULL AND NOT ST_IsEmpty(pt)),
    measured AS MATERIALIZED (SELECT o.*,d.distance_m, (SELECT COUNT(*) FROM buildings b WHERE ST_DWithin(b.geom,o.pt,:r)) nearby FROM nonempty o CROSS JOIN LATERAL (SELECT MIN(ST_Distance(o.pt,r.geom)) distance_m FROM eligible_roads r WHERE ST_DWithin(o.pt,r.geom,31)) d WHERE d.distance_m<=30),
    scored AS (SELECT *,ROUND((70*nearby::numeric/NULLIF(MAX(nearby) OVER(),0)+30*(1-distance_m/30))::numeric,1)::float suitability_score FROM measured WHERE nearby>0),
    ranked AS (SELECT *, ROW_NUMBER() OVER(PARTITION BY grid_x,grid_y ORDER BY suitability_score DESC,designation,ST_X(pt),ST_Y(pt)) rank FROM scored)
    SELECT grid_x,grid_y,building_count,designation,planning_group,nearby AS nearby_buildings,ROUND(distance_m::numeric,2)::float distance_to_road_m,suitability_score,ST_AsGeoJSON(ST_Transform(pt,4326)) geometry FROM ranked WHERE rank=1 ORDER BY suitability_score DESC,grid_x,grid_y LIMIT :lim''',r=r,lim=limit,**p)
    for i,x in enumerate(rr,1):
        x['candidate_id']=f'C{i:02d}'
        x.pop('uncovered_buildings_nearby',None)
    return {'radius_m':r,'candidate_count':len(rr),'candidates':[ {k:v for k,v in x.items() if k!='geometry'} for x in rr],'candidates_geojson':fc(rr),'data_mode':'REAL','notice':'ترشيح أولي: 70% عدد المباني القريبة و30% القرب من طريق مركبات؛ 30 م حد افتراضي و2 م ابتعاد عن مبانٍ مرسومة. ليست مواقع تركيب معتمدة ولا تقدير فجوة الخدمة. يلزم فحص الملكية والسلامة والوصول الفعلي والبلدية.','source':'OSM + GeoMOLG'}
