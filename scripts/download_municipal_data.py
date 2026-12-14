import json,time
from pathlib import Path
import requests

OUT=Path("data/processed"); OUT.mkdir(parents=True,exist_ok=True)
BASE="https://service.ramallah-gis.ps/arcgis/rest/services/Basemap"
BUILDINGS=f"{BASE}/Ramallah_Buildings/MapServer/0/query"
DUMPS=f"{BASE}/DumpSite/MapServer/0/query"

def download(url,where,name,fields="*"):
    features=[]; offset=0; size=1000
    while True:
        params={"where":where,"outFields":fields,"returnGeometry":"true","outSR":"4326","f":"geojson","resultOffset":offset,"resultRecordCount":size,"orderByFields":"OBJECTID"}
        r=requests.get(url,params=params,timeout=90); r.raise_for_status()
        data=r.json()
        if data.get("error"): raise RuntimeError(data["error"])
        page=data.get("features",[]); features.extend(page)
        if len(page)<size: break
        offset+=len(page); time.sleep(.2)
    target=OUT/f"{name}.geojson"
    target.write_text(json.dumps({"type":"FeatureCollection","features":features},ensure_ascii=False),encoding="utf-8")
    print(f"{name}: {len(features)} features -> {target}")
    return len(features)

def main():
    meta={"source":"Ramallah Municipality public ArcGIS REST","downloaded_at":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()),"note":"Buildings filtered to CITY=1 (Ramallah) and BUILDINSTATUS=2 (existing)."}
    try:
        meta["buildings_count"]=download(BUILDINGS,"CITY = 1 AND BUILDINSTATUS = 2","buildings","OBJECTID,BUILD_NO,QUARTER_NA,BUILDINSTATUS,CITY,ROAD_NAME_ARABIC,ROAD_NAME_ENGLISH,BUILDING_NAME,NUMBER_OF_FLOORS,NUMBER_OF_APARTMENTS")
    except Exception as e: meta["buildings_error"]=str(e); print("Buildings download failed:",e)
    try: meta["dump_sites_count"]=download(DUMPS,"1=1","dump_sites","*")
    except Exception as e: meta["dump_sites_error"]=str(e); print("Dump sites download failed:",e)
    (OUT/"municipal_source_metadata.json").write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding="utf-8")

if __name__=="__main__": main()
