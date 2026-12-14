from fastapi import FastAPI,HTTPException,Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel,Field
from fastapi.responses import RedirectResponse
from . import gis
from .rag import search_documents
from .assistant import answer, ServiceUnavailable
from sqlalchemy.exc import OperationalError
from fastapi.responses import JSONResponse

app=FastAPI(title='Smart Waste Management GIS – Ramallah',version='1.0.0')
app.add_middleware(CORSMiddleware,allow_origins=['http://localhost:5173','http://127.0.0.1:5173'],allow_methods=['*'],allow_headers=['*'])
class ChatRequest(BaseModel):
    question:str=Field(min_length=2,max_length=2000)
    context:dict|None=None
    point:dict|None=None
    area:dict|None=None

@app.exception_handler(OperationalError)
async def database_unavailable(request,exc):
    return JSONResponse(status_code=503,content={'detail':'خدمة البيانات غير متاحة حالياً؛ لم يتم حساب نتيجة.'})

@app.get('/')
def root(): return RedirectResponse('/docs')
@app.get('/api/status')
def status(): return gis.data_status()
@app.get('/api/analysis/coverage')
@app.get('/api/analysis/postgis-coverage')
def coverage(radius_m:float=Query(200,ge=1,le=3000)): return gis.coverage_analysis(radius_m)
@app.get('/api/analysis/suitability')
def suitability(radius_m:float=Query(200,ge=1,le=3000)): return gis.suitability_analysis(radius_m)
@app.get('/api/layers/{layer_name}')
def layer(layer_name:str):
    try: return gis.layer_geojson(layer_name)
    except ValueError as e: raise HTTPException(404,str(e))
@app.get('/api/documents/search')
def documents(query:str): return {'results':search_documents(query)}
@app.post('/api/chat')
async def chat(payload:ChatRequest):
    try: return await answer(payload.question,payload.context,payload.point,payload.area)
    except (ServiceUnavailable,OperationalError): raise HTTPException(503,'خدمة التحليل أو البيانات غير متاحة حالياً؛ لم يتم حساب نتيجة.')
    except ValueError as exc: raise HTTPException(400,str(exc))
    except Exception: raise HTTPException(503,'تعذر تنفيذ التحليل حالياً؛ لم يتم حساب نتيجة.')
