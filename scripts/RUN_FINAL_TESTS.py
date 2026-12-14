"""Read-only acceptance tests for Smart Waste Ramallah; Python 3.11, stdlib only."""
import csv
import json
import time
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError

BASE = 'http://127.0.0.1:8000'
OUT = Path.cwd() / 'docs' / 'final_test_results.csv'
OUT.parent.mkdir(exist_ok=True, parents=True)
FIELDS = ['id','question','expected_tool','expected_result','actual_tool','assistant_mode','transport','http_status','status','actual_result','answer','sources','seconds']

# GeoJSON is [longitude, latitude]. The outside polygon and point are intentional negative tests.
OUTSIDE = {'type':'Polygon','coordinates':[[[35.30,31.90],[35.31,31.90],[35.31,31.91],[35.30,31.91],[35.30,31.90]]]}
INSIDE = {'type':'Polygon','coordinates':[[[35.201,31.903],[35.203,31.903],[35.203,31.905],[35.201,31.905],[35.201,31.903]]]}
point = {'lat':31.90441,'lon':35.20225}
contexts = {}
coverage_counts = {}


def request(path, payload=None):
    req = Request(BASE+path, data=None if payload is None else json.dumps(payload,ensure_ascii=False).encode('utf-8'), headers={'Content-Type':'application/json'})
    try:
        with urlopen(req,timeout=150) as response:
            return response.status,json.load(response)
    except HTTPError as exc:
        try: body=json.loads(exc.read())
        except Exception: body={}
        return exc.code,body


def cases():
    # Based on the project's docs/test_queries_ar.csv. Follow-ups use the returned context.
    return [
    (1,'مساحة منطقة الدراسة','select_study_area','18.14 km2',{}),
    (2,'حلل قرب نقاط النفايات ضمن 200 متر','analyze_waste_coverage','116 / 3992',{}),
    (3,'وماذا عن 300 متر؟','analyze_waste_coverage','300 m; count >= 116',{'previous':2}),
    (4,'حلل التغطية ضمن 100 متر','analyze_waste_coverage','100 m; count <= 116',{}),
    (5,'ضمن 500 متر','analyze_waste_coverage','500 m; count >= 116',{'previous':2}),
    (6,'اقترح مواقع حاويات ضمن 200 متر','analyze_candidate_sites','10 candidates; road <= 30 m',{}),
    (7,'اقترح مواقع ضمن 100 متر','analyze_candidate_sites','100 m; candidates respect constraints',{'previous':6}),
    (8,'ما كثافة المباني؟','get_layer','221 cells',{}),
    (9,'أظهر الطبقات','get_data_status','7 layers with counts',{}),
    (10,'مساحات استعمالات الأراضي','landuse_summary','97.93%',{}),
    (11,'شو استعمال الأرض في النقطة المحددة؟','landuse_at','nonempty designations',{'inside_point':True}),
    (12,'شو استعمال الأرض في النقطة المحددة؟','help','request a point',{}),
    (13,'أقرب طريق','nearest_road','nonnegative distance',{'inside_point':True}),
    (14,'أقرب طريق','help','request a point',{}),
    (15,'كم سكان رام الله 2026؟','pcbs_indicator','46528',{}),
    (16,'كم سكان رام الله 2017؟','pcbs_indicator','38660',{}),
    (17,'وماذا عن 2020؟','pcbs_indicator','41246',{'previous':15}),
    (18,'كم سكان رام الله 2030؟','pcbs_indicator','no data',{}),
    (19,'كم سكان نابلس؟','help','out-of-scope refusal',{}),
    (20,'كم سكان رام الله 2026؟','pcbs_indicator','no custom-area population',{'area':INSIDE}),
    (21,'ما توصيات خطة البلدية بشأن مسارات الجمع؟','search_waste_documents','SEACAP p52',{}),
    (22,'ما تقول خطة البلدية عن GPS؟','search_waste_documents','SEACAP p52',{}),
    (23,'ما القانون حول أماكن الحاويات؟','search_waste_documents','article 8',{}),
    (24,'ما قانون استيراد السيارات الكهربائية؟','search_waste_documents','no matching passage',{}),
    (25,'ما خطة البلدية عن الفرز؟','search_waste_documents','SEACAP p52',{}),
    (26,'كم عدد المدارس؟','help','unavailable layer refusal',{}),
    (27,'أين أقرب مستشفى؟','help','unavailable layer refusal',{}),
    (28,'حلل التغطية ضمن 4000 متر','analyze_waste_coverage','reject invalid radius',{}),
    (29,'مساحة منطقة الدراسة','select_study_area','outside polygon: 0 km2',{'area':OUTSIDE}),
    (30,'شو استعمال الأرض في النقطة المحددة؟','landuse_at','outside point: no data',{'point':{'lat':31.905,'lon':35.305}}),
    ]


def check(i,d,answer):
    if i in (1,29):
        v=d['area_km2']; return abs(v-(18.14 if i==1 else 0))<0.005,v
    if i in (2,3,4,5):
        radius={2:200,3:300,4:100,5:500}[i]; n=d['total_buildings']; c=d['covered_buildings']; u=d['uncovered_buildings']
        ok=n==3992 and c+u==n and 0<=c<=n and d['radius_m']==radius and abs(d['coverage_percent']-round(100*c/n,2))<.01
        ok=ok and (c==116 if i==2 else c<=116 if i==4 else c>=116)
        if i==5 and 300 in coverage_counts: ok=ok and c>=coverage_counts[300]
        coverage_counts[radius]=c
        return ok,{'radius_m':d['radius_m'],'covered':c,'total':n}
    if i in (6,7):
        rows=d['candidates']; n=d['candidate_count']; r=200 if i==6 else 100
        ok=d['radius_m']==r and n==len(rows) and (n==10 if i==6 else 1<=n<=10) and all(0<=x['distance_to_road_m']<=30.02 and x['planning_group'] in ('residential','commercial') for x in rows)
        return ok,{'radius_m':d['radius_m'],'candidates':n,'max_road_m':max((x['distance_to_road_m'] for x in rows),default=None)}
    if i==8: return d['count']==221,d['count']
    if i==9:
        expected={'buildings':3992,'roads':1154,'waste_points':1,'ramallah_boundary':1,'landuse':2090,'building_density':221,'dump_sites':1}
        actual={k:v['count'] for k,v in d['layers'].items()}; return actual==expected,actual
    if i==10: return abs(d['coverage_percentage']-97.93)<.01,d['coverage_percentage']
    if i==11: return bool(d['rows']),d['rows']
    if i in (12,14): return 'نقطة' in answer,answer
    if i==13: return bool(d['rows']) and d['rows'][0]['distance_m']>=0,d['rows']
    if i in (15,16,17):
        year,n={15:(2026,46528),16:(2017,38660),17:(2020,41246)}[i]; rows=d['rows']; return bool(rows) and rows[0]['year']==year and rows[0]['population']==n,rows
    if i in (18,20,30): return d['rows']==[],d['rows']
    if i==19: return 'رام الله' in answer and ('يقتصر' in answer or 'نطاق' in answer),answer
    if i in (26,27): return 'غير متاح' in answer or 'لا يمكن' in answer,answer
    if i in (21,22,23,24,25):
        rows=d['results']; ok=not rows if i==24 else any(str(x.get('article'))=='8' and x.get('url') for x in rows) if i==23 else any(x.get('page')==52 and 'SEACAP' in x.get('source','') and x.get('url') for x in rows)
        return ok,[{k:x.get(k) for k in ('source','page','article','url')} for x in rows]
    return False,'unhandled test'


def run():
    global point
    status,_=request('/api/status')
    if status!=200: raise RuntimeError('Backend not ready: HTTP '+str(status))
    results=[]
    with OUT.open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=FIELDS);writer.writeheader()
        for i,q,tool,expected,opts in cases():
            start=time.monotonic(); payload={'question':q}; opts=dict(opts)
            previous=opts.pop('previous',None)
            if previous is not None: payload['context']=contexts.get(previous,{})
            if opts.pop('inside_point',False): payload['point']=point
            payload.update(opts)
            row=dict.fromkeys(FIELDS,'');row.update(id=i,question=q,expected_tool=tool,expected_result=expected,status='FAIL')
            try:
                code,b=request('/api/chat',payload);row['http_status']=code
                row['actual_tool']=b.get('tool','');row['assistant_mode']=b.get('assistant_mode','');row['transport']=b.get('transport','');row['answer']=b.get('answer','')
                if i==28:
                    detail=str(b.get('detail',''))
                    ok=code==400 and '3000' in detail
                    row['actual_result']=detail[:500]
                elif code!=200:
                    ok=False;row['actual_result']=str(b.get('detail','HTTP error'))[:500]
                else:
                    d=b.get('data',{});contexts[i]=b.get('context',{})
                    if b.get('tool')!=tool:
                        ok=False;row['actual_result']='Unexpected tool'
                    else:
                        ok,value=check(i,d,row['answer']);row['actual_result']=json.dumps(value,ensure_ascii=False)
                        if tool!='help': ok=ok and b.get('transport')=='MCP stdio'
                    sources=[str(d.get('source',''))]
                    for x in d.get('results',[])+d.get('rows',[]):
                        if isinstance(x,dict): sources.extend(str(x.get(k,'')) for k in ('url','source_url'))
                    row['sources']='; '.join(dict.fromkeys(x for x in sources if x))
                    if i==6 and d.get('candidates_geojson',{}).get('features'):
                        lon,lat=d['candidates_geojson']['features'][0]['geometry']['coordinates'];point={'lon':lon,'lat':lat}
                row['status']='PASS' if ok else 'FAIL'
            except Exception as exc:
                row['actual_result']=type(exc).__name__+': '+str(exc)[:500]
            row['seconds']=round(time.monotonic()-start,2);writer.writerow(row);f.flush();results.append(row)
            print(f"{i:02d}/30 {row['status']:4} | {row['actual_tool'] or '-'} | {row['assistant_mode'] or '-'} | HTTP {row['http_status']}",flush=True)
            if i!=30: time.sleep(3)
    passed=sum(x['status']=='PASS' for x in results)
    llm=sum(x['assistant_mode']=='llm_tool_selection' for x in results)
    fallback=sum('fallback' in x['assistant_mode'] for x in results)
    correct=sum(x['actual_tool']==x['expected_tool'] for x in results if x['id']!=28)
    print(f'\nPASS: {passed}/30 | FAIL: {30-passed}/30')
    print(f'Correct tool: {correct}/29 (excludes invalid-radius HTTP test)')
    print(f'LLM selections: {llm}/30 | Fallback: {fallback}/30')
    print('Results:',OUT)
    print('PASS checks API results and routing; only earlier QGIS comparisons independently validate spatial numbers.')

if __name__=='__main__': run()
