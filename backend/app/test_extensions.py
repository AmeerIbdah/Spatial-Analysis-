"""Run locally for unit tests; --live additionally uses the existing Docker API and isolated failure simulation."""
import os, sys, json, unittest
from unittest.mock import patch
from . import planning_extensions as x
from .assistant import route, format_answer
from .rag import search_documents
from .config import DATA_DIR

class Extensions(unittest.TestCase):
    def test_intents(self):
        self.assertEqual(route('كم عدد الأسر والمساكن في رام الله 2017؟')[0],'pcbs_census')
        self.assertEqual(route('اعمل تحليل متكامل للنفايات ضمن 200 متر')[0],'integrated_waste_plan')
        self.assertEqual(route('اقترح مسار شاحنة جمع النفايات')[0],'collection_network_route')
        self.assertEqual(route('كم عدد المدارس؟')[0],None)
    def test_pcbs_snapshot(self):
        import csv
        with (DATA_DIR/'pcbs_census.csv').open(encoding='utf8') as f: rr={r['indicator']:r for r in csv.DictReader(f)}
        self.assertEqual(float(rr['private_households']['value']),8918)
        self.assertEqual(float(rr['housing_units']['value']),17136)
        self.assertTrue(all(r['locality_code']=='301810' and r['source_page']=='49' for r in rr.values()))
        self.assertEqual(x.census_indicators(year=2026)['rows'],[])
        self.assertEqual(x.census_indicators(area={'type':'Polygon'})['rows'],[])
    def test_legal_passage(self):
        self.assertTrue(any(r.get('article')=='9' for r in search_documents('ما القانون حول مركبات نقل النفايات؟')))
        self.assertEqual(search_documents('ما قانون استيراد السيارات الكهربائية؟'),[])
        for q, key in [('ما توصيات خطة البلدية بشأن مسارات الجمع؟','page'),('ما تقول خطة البلدية عن GPS؟','page'),('ما خطة البلدية عن الفرز؟','page'),('ما القانون حول أماكن الحاويات؟','article')]:
            expected=8 if key=='article' else 52
            self.assertTrue(any(str(r.get(key))==str(expected) for r in search_documents(q)),q)
    def test_directed_graph(self):
        def f(c,**kw): return {'geometry':{'type':'LineString','coordinates':c},'properties':{'highway':'residential',**kw}}
        a=[35.20,31.90]; b=[35.201,31.90]; c=[35.202,31.90]; d=[35.203,31.90]
        g=x.build_graph([f([a,b],oneway='yes'),f([b,c]),f([c,d],access='private')]);self.assertEqual(len(g),3)
        start=next(iter(g)); end=list(g)[-1]
        self.assertIn(end,x.shortest(g,start)[0]);self.assertNotIn(start,x.shortest(g,end)[0])
        features=[{'geometry':{'type':'Point','coordinates':n},'properties':{'candidate_id':k}} for k,n in [('C01',a),('C02',b),('C03',c)]]
        r=x.route_candidates(g,features);self.assertEqual(r['visited_count'],3);self.assertGreater(r['network_distance_m'],0)
        r=x.route_candidates(g,list(reversed(features)));self.assertEqual(r['visited_count'],2);self.assertEqual(r['unreachable'][0]['candidate_id'],'C01')
    def test_real_road_graph(self):
        rr=json.loads((DATA_DIR/'ramallah'/'roads.geojson').read_text(encoding='utf8'))['features'];g=x.build_graph(rr)
        self.assertGreater(len(g),100);self.assertTrue(all(w>0 for neighbors in g.values() for w in neighbors.values()))
        start=max(g,key=lambda n:len(x.shortest(g,n)[0])) if len(g)<100 else next(n for n in g if g[n]);self.assertGreater(len(x.shortest(g,start)[0]),1)
    def test_integrated(self):
        with patch.object(x.gis,'suitability_analysis',return_value={'candidate_count':1,'notice':'preliminary'}),patch.object(x.gis,'population',return_value={'rows':[{'population':46528,'year':2026,'source_url':'pcbs'}]}),patch.object(x,'census_indicators',return_value={'rows':[{'indicator':'private_households','value':8918,'source_url':'census'},{'indicator':'housing_units','value':17136,'source_url':'census'}]}):
            d=x.integrated_plan(); a=format_answer('integrated_waste_plan',d); self.assertIn('46,528',a);self.assertIn('8,918',a);self.assertIn('17,136',a);self.assertTrue(d['results'])

def live():
    import requests
    from fastapi.testclient import TestClient
    from .main import app
    def ask(q,**kwargs):
        r=requests.post('http://127.0.0.1:8000/api/chat',json={'question':q,**kwargs},timeout=150);r.raise_for_status();d=r.json();assert d['transport']=='MCP stdio';return d
    d=ask('كم عدد الأسر والمساكن في رام الله 2017؟'); vals={r['indicator']:float(r['value']) for r in d['data']['rows']};assert vals['private_households']==8918 and vals['housing_units']==17136; print('PASS census API + MCP')
    d=ask('اعمل تحليل متكامل للنفايات ضمن 200 متر');assert d['data']['candidate_count']==10 and d['data']['population_context']['rows'][0]['population']==46528 and d['data']['results'];print('PASS integrated GIS + PCBS + RAG API + MCP')
    d=ask('اقترح مسار شاحنة جمع النفايات');r=d['data'];assert r['candidate_count']==10 and r['visited_count']+len(r['unreachable'])==10 and r['network_distance_m']>=0;assert r['visited_count']>=2 and r['network_distance_m']>0 and r['geojson']['features'],r;print('PASS route API + MCP:',r['visited_count'],'/10 stops,',r['network_distance_m'],'m; excluded:',r['unreachable'])
    # Only this disposable test process and its MCP subprocess get an unavailable DB URL.
    # Existing API, database, volumes, Groq key and configuration are not changed.
    with patch.dict(os.environ,{'DATABASE_URL':'postgresql+psycopg://invalid:invalid@127.0.0.1:1/invalid?connect_timeout=2','OPENAI_API_KEY':''}):
        with TestClient(app) as client:
            r=client.post('/api/chat',json={'question':'مساحة منطقة الدراسة'});assert r.status_code==503 and 'لم يتم حساب نتيجة' in r.json()['detail'],r.text
    print('PASS isolated database connection failure: HTTP 503, no fabricated result')
    # Simulate inaccessible LLM in another isolated test context using the live DB.
    with patch.dict(os.environ,{'OPENAI_API_KEY':'test-only','OPENAI_BASE_URL':'http://127.0.0.1:1/v1'}):
        with TestClient(app) as client:
            r=client.post('/api/chat',json={'question':'مساحة منطقة الدراسة'});assert r.status_code==200 and r.json()['assistant_mode']=='local_rules_fallback' and abs(r.json()['data']['area_km2']-18.14)<.02,r.text
    print('PASS isolated LLM failure: fallback returns verified GIS result')

if __name__=='__main__':
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(Extensions)
    if not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful(): sys.exit(1)
    if '--live' in sys.argv: live()
