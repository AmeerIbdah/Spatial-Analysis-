"""Read-only waste planning extensions. No municipal operational approval is implied."""
import heapq, math, json
from . import gis
from .rag import search_documents
from pyproj import Transformer
from shapely.geometry import shape

CENSUS_NOTICE = 'تعداد 2017، منشور في ديسمبر 2019؛ مساكن وليس مساكن مأهولة فقط. على مستوى تجمع رام الله، لا يوزع على الأحياء. تطابق هندسة الحدود غير متحقق.'

def census_indicators(indicator='all', year=2017, area=None):
    allowed={'all','private_households','housing_units','average_household_size','census_population','census_buildings','establishments'}
    if indicator not in allowed or int(year)!=2017 or area is not None:
        return {'rows':[], 'notice':'مؤشرات التعداد المتاحة لتجمع رام الله في 2017 فقط؛ لا تتوفر للمضلع المختار أو الفترة المطلوبة.'}
    rr=gis.rows('''SELECT i.indicator,i.value,i.unit,i.year,i.locality_code,i.locality_name,i.data_type,i.source_title,i.source_url,i.publication_date,i.source_page,c.boundary_code,c.geometry_status FROM pcbs_census i JOIN geography_crosswalk c ON i.locality_code::text=c.pcbs_code WHERE (:indicator='all' OR i.indicator=:indicator) ORDER BY i.indicator''',indicator=indicator)
    return {'rows':rr,'notice':CENSUS_NOTICE,'source':'PCBS census 2017, Table 8, p.49'}

def integrated_plan(radius_m=200,year=2026,area=None):
    candidates=gis.suitability_analysis(radius_m,area,10)
    # Statistics are locality-wide context, explicitly not allocated to a selected polygon.
    pop=gis.population(year,'Ramallah',None)
    census=census_indicators()
    docs=search_documents('ما القانون حول أماكن الحاويات؟')
    return {**candidates,'population_context':pop,'census_context':census,'results':docs,
            'notice':candidates['notice']+' إحصاءات PCBS للسياق على مستوى التجمع كله، لا تمثل سكان المواقع أو المضلع ولا تحدد كمية النفايات. الوثائق لا تمنح ترخيصاً.'}

ALLOWED={'residential','unclassified','tertiary','tertiary_link','secondary','secondary_link','primary','primary_link','service'}
BLOCKED={'private','no','military','destination','customers','delivery','permit','agricultural','forestry','emergency'}

def build_graph(features):
    graph={}
    forward=Transformer.from_crs(4326,28191,always_xy=True)
    for feature in features:
        p=feature.get('properties',{})
        if p.get('highway') not in ALLOWED or any(str(p.get(k) or '').lower() in BLOCKED for k in ('access','motor_vehicle','motorcar','hgv')): continue
        one=str(p.get('oneway') or '').lower()
        if one not in ('','yes','1','true','no','0','false','-1','reverse'): continue
        if p.get('junction')=='roundabout' and not one: one='yes'
        g=shape(feature['geometry'])
        if g.geom_type not in ('LineString','MultiLineString'): continue
        for line in ([g] if g.geom_type=='LineString' else g.geoms):
            # Share only matching recorded vertices; no planar crossing inference.
            coords=[tuple(round(v,3) for v in forward.transform(*c[:2])) for c in line.coords]
            for a,b in zip(coords,coords[1:]):
                w=math.dist(a,b)
                if w==0: continue
                graph.setdefault(a,{}); graph.setdefault(b,{})
                if one not in ('-1','reverse'): graph[a][b]=min(w,graph[a].get(b,math.inf))
                if one not in ('yes','1','true'): graph[b][a]=min(w,graph[b].get(a,math.inf))
    return graph

def shortest(graph,start):
    distances={start:0.0}; prev={}; heap=[(0.0,start)]
    while heap:
        d,a=heapq.heappop(heap)
        if d!=distances[a]: continue
        for b,w in graph[a].items():
            nd=d+w
            if nd<distances.get(b,math.inf):
                distances[b]=nd; prev[b]=a; heapq.heappush(heap,(nd,b))
    return distances,prev

def route_candidates(graph, features, snap_limit=60):
    forward=Transformer.from_crs(4326,28191,always_xy=True)
    reverse=Transformer.from_crs(28191,4326,always_xy=True)
    remaining={}; skipped=[]; route_rows=[]; legs=[]; total=0.0
    for f in features:
        label=f['properties']['candidate_id']; xy=forward.transform(*f['geometry']['coordinates'][:2])
        if not graph: skipped.append({'candidate_id':label,'reason':'no eligible network'}); continue
        node=min(graph,key=lambda n:math.dist(n,xy)); dist=math.dist(node,xy)
        if dist>snap_limit: skipped.append({'candidate_id':label,'reason':'no vertex within 60 m'}); continue
        remaining[label]=(node,dist)
    if remaining:
        label=next(iter(remaining)); current,snap=remaining.pop(label)
        route_rows.append({'candidate_id':label,'stop':1,'leg_m':0.0,'snap_m':round(snap,2)})
        while remaining:
            d,prev=shortest(graph,current)
            reachable=[k for k,(n,s) in remaining.items() if n in d]
            if not reachable:
                skipped.extend({'candidate_id':k,'reason':'no directed path from last stop'} for k in remaining); break
            label=min(reachable,key=lambda k:(d[remaining[k][0]],k)); end,snap=remaining.pop(label)
            path=[end]
            while path[-1]!=current: path.append(prev[path[-1]])
            path.reverse(); total+=d[end]
            if len(path)>1:
                legs.append({'type':'Feature','geometry':{'type':'LineString','coordinates':[list(reverse.transform(*n)) for n in path]},'properties':{'to':label,'leg_m':round(d[end],2)}})
            route_rows.append({'candidate_id':label,'stop':len(route_rows)+1,'leg_m':round(d[end],2),'snap_m':round(snap,2)})
            current=end
    return {'rows':route_rows,'geojson':{'type':'FeatureCollection','features':legs},'network_distance_m':round(total,2),'visited_count':len(route_rows),'unreachable':skipped,'candidate_count':len(features)}

def collection_route(radius_m=200,area=None):
    candidates=gis.suitability_analysis(radius_m,area,10)
    # Use the supplied clipped snapshot: retains oneway/access attributes.
    from .config import DATA_DIR
    roads=json.loads((DATA_DIR/'ramallah'/'roads.geojson').read_text(encoding='utf8'))['features']
    result=route_candidates(build_graph(roads),candidates['candidates_geojson']['features'])
    return {**result,'radius_m':radius_m,'candidates_geojson':candidates['candidates_geojson'],'source':'OSM / Geofabrik + GeoMOLG','notice':'مسار تجريبي مفتوح يبدأ بأول موقع قابل للربط؛ Dijkstra وترتيب أقرب محطة قابلة للوصول، ليس أمثل عالمياً. الربط بأقرب رأس ضمن 60م، ولا تدخل مسافة الربط في طول المسار. يحترم اتجاهات OSM المتاحة؛ قيود الانعطاف والوزن والارتفاع والحواجز والتصاريح غير مكتملة. لا يُستخدم للملاحة الفعلية.'}
