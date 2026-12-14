"""Run inside the backend container against the running API."""
import requests
BASE='http://127.0.0.1:8000'
def get(path):
    r=requests.get(BASE+path,timeout=120);r.raise_for_status();return r.json()
def ask(q,**kwargs):
    r=requests.post(BASE+'/api/chat',json={'question':q,**kwargs},timeout=150);r.raise_for_status();return r.json()
def main():
    s=get('/api/status');assert s['layers']['buildings']['count']==3992
    assert s['layers']['landuse']['count']==2090
    c=get('/api/analysis/coverage?radius_m=200');assert (c['total_buildings'],c['covered_buildings'])==(3992,116),c['covered_buildings']
    d=ask('كم عدد سكان رام الله 2026؟');assert d['data']['rows'][0]['population']==46528 and d['transport']=='MCP stdio',d
    d=ask('مساحة منطقة الدراسة');assert abs(d['data']['area_km2']-18.14)<.02,d
    d=ask('مساحات استعمالات الأراضي');assert abs(d['data']['coverage_percentage']-97.93)<.05,d['data']['coverage_percentage']
    d=ask('ما توصيات خطة البلدية بشأن مسارات الجمع؟');assert d['data']['results'],d
    d=ask('اقترح مواقع حاويات ضمن 200 متر');assert d['data']['candidate_count']>0,d
    assert all(x['distance_to_road_m']<=30.01 for x in d['data']['candidates'])
    print('API + MCP smoke tests passed: counts, coverage, PCBS, study area, land use, RAG, candidates.')
if __name__=='__main__': main()
