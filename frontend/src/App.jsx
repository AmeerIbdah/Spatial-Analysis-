import { useCallback, useEffect, useRef, useState } from 'react';
import { GeoJSON, MapContainer, Marker, Polygon, TileLayer, useMap, useMapEvents } from 'react-leaflet';
import L from 'leaflet';
import {
  Recycle, Send, MapPin, Layers, MessageCircle, BarChart3, Info, Map as MapIcon,
  Loader2, Maximize2, Minimize2, LocateFixed, RotateCcw, Download, Route,
  Users, FileText, CircleDot, Building2, Navigation, CheckCircle2,
  RefreshCw, LayoutDashboard, Search, Sparkles, ArrowDown, Eye, EyeOff
} from 'lucide-react';

const API = import.meta.env.VITE_API_URL || 'http://localhost:8000';
const DEFAULT_VISIBLE = { ramallah_boundary: true, waste_points: true, roads: true };
const INITIAL_MESSAGE = { role: 'assistant', text: 'أهلاً! اختر تحليلاً سريعاً أو اكتب سؤالك بالعربية. سأعرض نتائج التحليل على الخريطة وفي جدول النتائج.' };
const LAYERS = {
  ramallah_boundary: { label: 'حدود الدراسة', color: '#0f766e', source: 'UNDP' },
  waste_points: { label: 'نقاط النفايات المسجلة', color: '#0284c7', source: 'OSM' },
  buildings: { label: 'المباني', color: '#64748b', source: 'OSM' },
  roads: { label: 'الطرق', color: '#64748b', source: 'OSM' },
  landuse: { label: 'استعمالات الأراضي', color: '#8b5cf6', source: 'GeoMOLG' },
  building_density: { label: 'كثافة المباني', color: '#d97706', source: 'PostGIS' },
  dump_sites: { label: 'المكب (مرجعي)', color: '#b45309', source: 'البلدية' },
};
const TOOLS = {
  analyze_waste_coverage: 'تحليل القرب', analyze_candidate_sites: 'ترشيح المواقع',
  collection_network_route: 'مسار جمع النفايات', integrated_waste_plan: 'التحليل المتكامل',
  pcbs_indicator: 'الإسقاط السكاني', pcbs_census: 'مؤشرات التعداد',
  search_waste_documents: 'الوثائق والمصادر', landuse_summary: 'استعمالات الأراضي',
  landuse_at: 'استعمال الأرض عند النقطة', nearest_road: 'أقرب طريق',
  select_study_area: 'مساحة الدراسة', get_layer: 'عرض طبقة', get_data_status: 'حالة البيانات',
  help: 'مساعدة',
};
const MODES = { llm_tool_selection: 'اختيار الأداة بالذكاء الاصطناعي', local_rules: 'اختيار بقواعد محلية', local_rules_fallback: 'اختيار احتياطي محلي' };
const COLUMNS = {
  candidate_id:'الموقع', stop:'ترتيب المحطة', leg_m:'طول المقطع (م)', snap_m:'بعد الربط (م)',
  indicator:'المؤشر', source_page:'صفحة المصدر', suitability_score:'درجة الملاءمة',
  road_distance_m:'بعد الطريق (م)', distance_to_road_m:'بعد الطريق (م)', distance_m:'المسافة (م)',
  nearby_buildings:'المباني القريبة', uncovered_buildings_nearby:'المباني القريبة',
  building_count:'عدد المباني', feature_count:'عدد العناصر', designation:'التصنيف',
  planning_group:'المجموعة التخطيطية', land_use:'استعمال الأرض', area_m2:'المساحة (م²)',
  area_dunums:'المساحة (دونم)', percent:'النسبة (%)', percentage:'النسبة (%)',
  population:'السكان', year:'السنة', value:'القيمة', unit:'الوحدة',
  lat:'خط العرض', lon:'خط الطول', grid_x:'إحداثي الشبكة X', grid_y:'إحداثي الشبكة Y',
  highway:'نوع الطريق', locality_code:'رمز التجمع', locality_name:'التجمع',
  boundary_code:'رمز الحدود', data_type:'نوع البيانات'
};
const INDICATORS = { private_households:'الأسر الخاصة', housing_units:'المساكن', average_household_size:'متوسط حجم الأسرة', census_population:'سكان التعداد', census_buildings:'مباني التعداد', establishments:'المنشآت' };
const number = (v) => v == null ? '—' : typeof v === 'number' ? v.toLocaleString('en-US', { maximumFractionDigits: 2 }) : String(v);
const isGeo = (g) => !!g && (g.type === 'Feature' || (g.type === 'FeatureCollection' && !!g.features?.length));
const resultRows = (d) => d?.rows || d?.candidates || [];
const outputGeo = (data) => ['buffer_geojson','coverage_geojson','candidates_geojson','geojson','waste_geojson']
  .flatMap(key => isGeo(data[key]) ? [{ key, geo: data[key] }] : []);
const fileStamp = () => new Date().toISOString().replace(/[:.]/g, '-').slice(0, 19);
function saveFile(content, filename, type) {
  const url = URL.createObjectURL(new Blob([content], {type}));
  const a = document.createElement('a');
  a.href = url; a.download = filename;
  document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
function exportCSV(rows) {
  const keys = [...new Set(rows.flatMap(r => Object.keys(r)))];
  const escape = v => {
    let s = String(v ?? '');
    if (/^[=+@-]/.test(s) && typeof v !== 'number') s = "'" + s;
    return '"' + s.replaceAll('"', '""') + '"';
  };
  saveFile('\ufeff' + [keys.map(escape).join(','), ...rows.map(r=>keys.map(k=>escape(r[k])).join(','))].join('\r\n'), 'ramallah-results-'+fileStamp()+'.csv', 'text/csv;charset=utf-8');
}
function exportGeo(data) {
  const features = outputGeo(data).flatMap(({key,geo}) => (geo.type === 'Feature' ? [geo] : geo.features)
    .map(f=>({...f, properties:{...f.properties, analysis_layer:key}})));
  saveFile(JSON.stringify({type:'FeatureCollection',features},null,2), 'ramallah-analysis-'+fileStamp()+'.geojson','application/geo+json');
}
async function api(path, options) {
  const response = await fetch(API + path, options);
  const data = await response.json();
  if (!response.ok) throw Error(typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail || response.status));
  return data;
}
function popup(layer, lines) {
  const el = document.createElement('div');
  el.dir = 'rtl'; el.className = 'map-popup';
  for (const [title, value] of lines) {
    const row = document.createElement('div');
    row.textContent = title + ': ' + number(value);
    el.appendChild(row);
  }
  layer.bindPopup(el);
}
function Picker({ drawing, onClick }) {
  useMapEvents({ click: e => onClick([e.latlng.lat, e.latlng.lng], drawing) });
  return null;
}
function MapControl({ boundary, result, viewCommand, focused }) {
  const map = useMap();
  const fittedBoundary = useRef(false), lastCommand = useRef(0);
  const fit = useCallback(geo => {
    if (!isGeo(geo)) return false;
    const bounds = L.geoJSON(geo).getBounds();
    if (!bounds.isValid()) return false;
    map.fitBounds(bounds, { padding: [35,35], maxZoom: 17, animate: false });
    return true;
  }, [map]);
  useEffect(() => {
    const observer = new ResizeObserver(() => map.invalidateSize({pan:false}));
    observer.observe(map.getContainer());
    return () => observer.disconnect();
  }, [map]);
  useEffect(() => {
    if (boundary && !fittedBoundary.current) { fittedBoundary.current = fit(boundary); }
  }, [boundary,fit]);
  useEffect(() => {
    if (!result) return;
    const d = result.data || {};
    fit(d.candidates_geojson || d.buffer_geojson || d.geojson || d.coverage_geojson);
  }, [result,fit]);
  useEffect(() => {
    if (!viewCommand.id || lastCommand.current === viewCommand.id) return;
    lastCommand.current = viewCommand.id;
    const d = result?.data || {};
    if (viewCommand.type === 'result' && fit(d.candidates_geojson || d.buffer_geojson || d.geojson || d.coverage_geojson)) return;
    if (!fit(boundary)) map.setView([31.904,35.203],13);
  }, [viewCommand, boundary, fit, map, result]); // User-triggered map commands.
  useEffect(() => { map.invalidateSize({pan:false}); }, [focused,map]);
  return null;
}
function layerStyle(name, f) {
  const v = f.properties?.building_count || 0;
  if (name === 'building_density') return {color:'#a16207',weight:1,fillColor:v>75?'#b91c1c':v>30?'#f59e0b':'#fef08a',fillOpacity:.63};
  if (name === 'landuse') return {color:'#7c3aed',weight:.6,fillOpacity:.16};
  if (name === 'ramallah_boundary') return {color:'#0f766e',weight:3,fillOpacity:0};
  if (name === 'roads') return {color:'#52667b',weight:1.6,opacity:.8};
  return {color:'#64748b',weight:.65,fillOpacity:.25};
}
function layerPoint(name, f, ll) {
  const color = LAYERS[name]?.color || '#0284c7';
  const pin = document.createElement('span');
  pin.className = 'data-point'; pin.style.background = color;
  return L.marker(ll,{icon:L.divIcon({className:'',html:pin,iconSize:[19,19],iconAnchor:[9,9]}),bubblingMouseEvents:false});
}
function numberedPoint(f, ll, routeRows) {
  const p = f.properties || {};
  const stop = routeRows?.find(r=>r.candidate_id === p.candidate_id);
  const label = stop ? String(stop.stop) : String(p.candidate_id || '').replace(/[^0-9]/g,'').replace(/^0+/,'');
  const node = document.createElement('span');
  node.className = 'candidate-pin' + (stop ? ' route-stop' : '');
  node.textContent = label || '•';
  const marker = L.marker(ll,{icon:L.divIcon({className:'',html:node,iconSize:[29,29],iconAnchor:[14,14]}),bubblingMouseEvents:false});
  popup(marker,[['الموقع',p.candidate_id],['درجة الملاءمة',p.suitability_score], ...(stop?[['ترتيب المحطة',stop.stop],['طول المقطع (م)',stop.leg_m]]:[])]);
  return marker;
}
function ResultTable({rows}) {
  const hidden = ['source_url','source_title','publication_date','geometry_status'];
  const important = ['candidate_id','stop','suitability_score','nearby_buildings','distance_to_road_m','leg_m','snap_m','designation','indicator','year','population','value','unit'];
  const keys = [...new Set(rows.flatMap(r=>Object.keys(r)))].filter(k=>!hidden.includes(k));
  keys.sort((a,b)=>(important.includes(a)?important.indexOf(a):100)-(important.includes(b)?important.indexOf(b):100));
  if (!rows.length) return null;
  return <div className="table-scroll" tabIndex={0} aria-label="جدول نتائج التحليل">
    <table><thead><tr>{keys.map(k=><th key={k}>{COLUMNS[k]||k}</th>)}</tr></thead>
      <tbody>{rows.map((r,i)=><tr key={i}>{keys.map(k=><td key={k}>{k==='indicator' ? INDICATORS[r[k]]||r[k] : number(r[k])}</td>)}</tr>)}</tbody>
    </table>
  </div>;
}
function Metric({label,value,unit,accent}) {
  return <div className={'result-metric '+(accent||'')}><span>{label}</span><strong><bdi>{number(value)}</bdi>{unit && <small>{unit}</small>}</strong></div>;
}
function CoverageChart({d}) {
  const pct = Number(d.coverage_percent);
  return <div className="coverage-chart">
    <div className="chart-title"><span>توزيع المباني حسب نطاق القرب</span><strong dir="ltr">{d.coverage_percent == null?'—':number(pct)+'%'}</strong></div>
    <div className="coverage-track" role="img" aria-label={'المباني ضمن النطاق: '+number(d.covered_buildings)+'، خارج النطاق: '+number(d.uncovered_buildings)}>
      {d.total_buildings>0 && <><div className="covered-segment" style={{width:Math.max(0,Math.min(100,pct))+'%'}}/><div className="uncovered-segment" style={{flex:1}}/></>}
    </div>
    <div className="chart-key"><span><i className="dot green"/>ضمن النطاق <bdi>{number(d.covered_buildings)}</bdi></span><span><i className="dot red"/>خارج النطاق <bdi>{number(d.uncovered_buildings)}</bdi></span></div>
  </div>;
}
function Results({result, resultRef}) {
  const d = result?.data || {};
  const rows = resultRows(d);
  const csvRows = rows.length ? rows : d.total_buildings !== undefined ? [{radius_m:d.radius_m,total_buildings:d.total_buildings,covered_buildings:d.covered_buildings,uncovered_buildings:d.uncovered_buildings,coverage_percent:d.coverage_percent,average_nearest_distance_m:d.average_nearest_distance_m,notice:d.notice}] : [];
  const [search,setSearch] = useState('');
  useEffect(()=>setSearch(''),[result]);
  const filtered = rows.filter(r=>Object.values(r).some(v=>String(v).toLowerCase().includes(search.toLowerCase())));
  const pop = d.population_context?.rows?.[0];
  const census = Object.fromEntries((d.census_context?.rows||[]).map(r=>[r.indicator,r.value]));
  const isRoute = result?.tool === 'collection_network_route';
  const sourceRows = [...rows, ...(d.population_context?.rows||[]), ...(d.census_context?.rows||[])];
  const sourceLinks = [...new Map(sourceRows.filter(r=>r.source_url).map(r=>[r.source_url,r.source_title||r.source_url])).entries()];
  return <section className="panel results-panel" ref={resultRef} aria-label="نتائج التحليل">
    <div className="results-heading"><div className="section-heading"><div className="section-icon"><BarChart3 size={23}/></div><div><h2>نتائج التحليل</h2><p>{result ? TOOLS[result.tool]||result.tool : 'تظهر المؤشرات والجداول والمصادر هنا بعد تنفيذ التحليل'}</p></div></div>
      {result && <div className="export-actions">
        {csvRows.length>0 && <button className="btn" onClick={()=>exportCSV(csvRows)}><Download size={16}/> CSV</button>}
        {outputGeo(d).length>0 && <button className="btn" onClick={()=>exportGeo(d)}><Download size={16}/> GeoJSON</button>}
        <button className="btn" onClick={()=>saveFile(JSON.stringify(result,null,2),'ramallah-result-'+fileStamp()+'.json','application/json')}><Download size={16}/> JSON</button>
      </div>}
    </div>
    {!result ? <div className="empty-result"><BarChart3 size={28}/><p>ابدأ من أدوات التحليل السريع أو اكتب سؤالاً للمساعد.</p></div> :
    <div className="result-body">
      {d.total_buildings!==undefined && <>
        <div className="result-metrics"><Metric label="إجمالي المباني" value={d.total_buildings}/><Metric label="ضمن النطاق" value={d.covered_buildings} accent="positive"/><Metric label="خارج النطاق" value={d.uncovered_buildings} accent="negative"/><Metric label="نطاق القرب" value={d.radius_m} unit="متر"/></div>
        <CoverageChart d={d}/>
      </>}
      {d.candidate_count!==undefined && <div className="result-metrics">
        <Metric label="المواقع المقترحة" value={d.candidate_count}/>
        {isRoute ? <><Metric label="المواقع المشمولة بالمسار" value={d.visited_count} accent="positive"/><Metric label="طول المسار" value={d.network_distance_m==null?null:d.network_distance_m/1000} unit="كم"/><Metric label="المواقع غير المشمولة" value={d.unreachable?.length}/></> :
          <><Metric label="نطاق التحليل" value={d.radius_m} unit="متر"/><Metric label="أعلى درجة ملاءمة" value={d.candidates?.length ? Math.max(...d.candidates.map(r=>r.suitability_score)) : null} unit="/ 100"/>{pop&&<Metric label={'إسقاط السكان '+pop.year} value={pop.population}/>}</>}
      </div>}
      {d.candidates?.length>0 && <div className="ranking"><h3>ترتيب المواقع حسب درجة الملاءمة</h3><div className="rank-grid">{d.candidates.map(r=><div className="rank-row" key={r.candidate_id}><bdi>{r.candidate_id}</bdi><div className="rank-track"><div style={{width:Math.min(100,Math.max(0,r.suitability_score))+'%'}}/></div><bdi>{number(r.suitability_score)}</bdi></div>)}</div></div>}
      {d.census_context && <div className="result-metrics"><Metric label="الأسر الخاصة (2017)" value={census.private_households}/><Metric label="المساكن (2017)" value={census.housing_units}/></div>}
      {result.tool==='pcbs_indicator'&&rows.length>0&&<div className="result-metrics"><Metric label={'إسقاط السكان '+rows[0].year} value={rows[0].population} unit="نسمة"/></div>}
      {d.area_km2!==undefined && <div className="result-metrics"><Metric label="مساحة الدراسة" value={d.area_km2} unit="كم²"/></div>}
      {d.coverage_percentage!==undefined && <div className="result-metrics"><Metric label="تغطية طبقة المخطط" value={d.coverage_percentage} unit="%"/><Metric label="المساحة غير المغطاة" value={d.unmapped_m2} unit="م²"/></div>}
      {isRoute && d.unreachable?.length>0 && <p className="notice">مواقع غير مشمولة: {d.unreachable.map(r=>r.candidate_id).join('، ')}</p>}
      {rows.length>0 && <><div className="table-heading"><h3>جدول البيانات <span>({filtered.length})</span></h3><label className="search-box"><Search size={16}/><input aria-label="بحث في الجدول" placeholder="بحث في النتائج" value={search} onChange={e=>setSearch(e.target.value)}/></label></div><ResultTable rows={filtered}/>{filtered.length===0&&<p>لا توجد نتائج مطابقة للبحث.</p>}</>}
      {d.results?.length>0 && <div className="sources"><h3>الوثائق المسترجعة</h3>{d.results.map((r,i)=><article className="source-card" key={i}><FileText size={20}/><div><a href={r.url} target="_blank" rel="noreferrer">{r.source} {r.page?' — ص '+r.page:r.article?' — المادة '+r.article:''}</a><p>{r.text}</p></div></article>)}</div>}
      {sourceLinks.length>0 && <div className="source-links"><h3>مصادر البيانات</h3>{sourceLinks.map(([url,title])=><a key={url} href={url} target="_blank" rel="noreferrer">{title}</a>)}</div>}
      {d.source && <p className="result-source"><Info size={16}/> المصدر: <bdi>{d.source}</bdi></p>}
      {d.notice && <p className="notice"><Info size={17}/><span>{d.notice}</span></p>}
      {!rows.length&&!d.results?.length&&d.total_buildings===undefined&&d.area_km2===undefined&&d.candidate_count===undefined&&<p className="result-response">{result.answer}</p>}
      <div className="result-provenance"><span><CheckCircle2 size={15}/> {MODES[result.assistant_mode]||result.assistant_mode||'—'}</span><bdi>{result.tool}</bdi>{result.transport&&<bdi>{result.transport}</bdi>}</div>
    </div>}
  </section>;
}

export default function App() {
  const [status,setStatus] = useState(null), [statusError,setStatusError] = useState(false), [statusLoading,setStatusLoading] = useState(true);
  const [layers,setLayers] = useState({}), [visible,setVisible] = useState({...DEFAULT_VISIBLE}), [layerErrors,setLayerErrors] = useState({});
  const [radius,setRadius] = useState(200), [result,setResult] = useState(null), [busy,setBusy] = useState(false), [error,setError] = useState('');
  const [question,setQuestion] = useState(''), [context,setContext] = useState({}), [point,setPoint] = useState(null);
  const [drawing,setDrawing] = useState(false), [vertices,setVertices] = useState([]), [area,setArea] = useState(null);
  const [messages,setMessages] = useState([INITIAL_MESSAGE]), [tab,setTab] = useState('layers');
  const [focused,setFocused] = useState(false), [basemap,setBasemap] = useState(true), [showResult,setShowResult] = useState(true);
  const [viewCommand,setViewCommand] = useState({type:'study',id:0});
  const chatScroll = useRef(null), resultRef = useRef(null), pending = useRef(false), loadingLayers = useRef(new Set());
  const refreshStatus = useCallback(async()=>{
    setStatusLoading(true);setStatusError(false);
    try {setStatus(await api('/api/status'));} catch {setStatusError(true);} finally {setStatusLoading(false);}
  },[]);
  useEffect(()=>{refreshStatus();},[refreshStatus]);
  const loadLayer = useCallback(async n=>{
    if (loadingLayers.current.has(n)) return;
    loadingLayers.current.add(n);
    setLayerErrors(e=>({...e,[n]:false}));
    try { const d=await api('/api/layers/'+n); setLayers(l=>({...l,[n]:d.geojson})); }
    catch { setLayerErrors(e=>({...e,[n]:true})); }
    finally { loadingLayers.current.delete(n); }
  },[]);
  useEffect(()=>{
    // Only request enabled layers; cache them for repeated toggles.
    Object.keys(visible).filter(n=>visible[n]&&!layers[n]&&!layerErrors[n]).forEach(loadLayer);
  },[visible,layers,layerErrors,loadLayer]);
  useEffect(()=>{const el=chatScroll.current;if(el)el.scrollTop=el.scrollHeight;},[messages,busy]);
  useEffect(()=>{
    if(!focused)return;
    const onKey=e=>{if(e.key==='Escape')setFocused(false);};
    window.addEventListener('keydown',onKey);return()=>window.removeEventListener('keydown',onKey);
  },[focused]);
  function clearSelection(){setArea(null);setVertices([]);setDrawing(false);setPoint(null);}
  function command(type){setViewCommand(v=>({type,id:v.id+1}));}
  function reset(){if(pending.current)return;setResult(null);setContext({});clearSelection();setVisible({...DEFAULT_VISIBLE});setShowResult(true);setBasemap(true);setError('');command('study');}
  function newChat(){if(pending.current)return;reset();setMessages([INITIAL_MESSAGE]);setQuestion('');}
  function clickMap(ll,draw){if(busy)return;if(draw)setVertices(v=>[...v,ll]);else setPoint({lat:ll[0],lon:ll[1]});}
  function finish(){
    if(vertices.length<3){setError('حدد ثلاث نقاط على الأقل');return;}
    const coords=vertices.map(([lat,lon])=>[lon,lat]);
    setArea({type:'Polygon',coordinates:[[...coords,coords[0]]]});setDrawing(false);setError('');
  }
  async function ask(q){
    if(!q.trim()||pending.current)return;
    pending.current=true;setBusy(true);setError('');
    setMessages(m=>[...m,{role:'user',text:q}]);
    try {
      const d=await api('/api/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({question:q,context,point,area})});
      setContext(d.context||{});setResult(d);setShowResult(true);setMessages(m=>[...m,{role:'assistant',text:d.answer}]);
    } catch(e){setError(e.message);setMessages(m=>[...m,{role:'assistant',text:'تعذر تنفيذ الطلب. تحقق من اتصال الخدمات وحاول مرة أخرى. لم تُحسب نتيجة جديدة، وقد تبقى نتيجة التحليل السابق معروضة.'}]);}
    finally{setBusy(false);pending.current=false;}
  }
  const data = result?.data || {};
  const count = n => status?.layers?.[n]?.count;
  const hasMapResult = outputGeo(data).length>0;
  const routeActive = result?.tool==='collection_network_route';
  const quick = [
    {label:'تحليل القرب',note:radius+' متر',icon:CircleDot,prompt:'حلل قرب نقاط النفايات ضمن '+radius+' متر'},
    {label:'ترشيح المواقع',note:'مواقع أولية',icon:MapPin,prompt:'اقترح مواقع حاويات ضمن '+radius+' متر'},
    {label:'مسار الشاحنة',note:'شبكة الطرق',icon:Route,prompt:'اقترح مسار شاحنة جمع النفايات ضمن '+radius+' متر'},
    {label:'بيانات السكان',note:'PCBS · 2026',icon:Users,prompt:'كم سكان رام الله 2026؟'},
    {label:'الوثائق والقوانين',note:'RAG',icon:FileText,prompt:'ما القانون حول أماكن الحاويات؟'},
    {label:'تحليل متكامل',note:'GIS + PCBS + RAG',icon:LayoutDashboard,prompt:'اعمل تحليل متكامل للنفايات ضمن '+radius+' متر'},
  ];
  const mapLegend = [
    ['#0f766e','حدود الدراسة',visible.ramallah_boundary],
    ['#0284c7','نقطة نفايات مسجلة',visible.waste_points],
    ['#52667b','الطرق',visible.roads],
    ['#64748b','المباني',visible.buildings],
    ['#8b5cf6','استعمالات الأراضي',visible.landuse],
    ['#b45309','المكب (مرجعي)',visible.dump_sites],
    ['#16a34a','ضمن النطاق',showResult&&isGeo(data.coverage_geojson)],
    ['#dc2626','خارج النطاق',showResult&&isGeo(data.coverage_geojson)],
    ['#0ea5e9','نطاق القرب',showResult&&isGeo(data.buffer_geojson)],
    ['#7c3aed','مواقع مقترحة',showResult&&isGeo(data.candidates_geojson)],
    ['#2563eb','المسار التجريبي',showResult&&routeActive&&isGeo(data.geojson)],
    ['#fef08a','كثافة ≤ 30',visible.building_density],
    ['#f59e0b','كثافة 31–75',visible.building_density],
    ['#b91c1c','كثافة > 75',visible.building_density],
  ];
  return <div className="app">
    <header className="topbar">
      <div className="brand"><div className="brand-icon"><Recycle size={28}/></div><div><h1>Smart Waste Ramallah</h1><p>منصة دعم القرار لإدارة النفايات</p></div></div>
      <div className="header-meta"><span className={'live-status '+(statusError?'failed':'')}><i className={status&&!statusError?'online':'offline'}/>{statusLoading?'جارٍ التحقق':statusError?'تعذر الاتصال':'البيانات متصلة'}</span><button className="top-button" onClick={refreshStatus} disabled={statusLoading} title="تحديث الاتصال"><RefreshCw size={17}/></button><span className="header-tag" dir="ltr">GIS · MCP · RAG</span></div>
    </header>
    <div className="page-content">
      <section className="overview" aria-label="ملخص البيانات">
        <div className="overview-title"><div className="region-icon"><MapPin size={22}/></div><div><span className="eyebrow">منطقة الدراسة</span><h2>رام الله</h2><span className="eyebrow">حدود تجمع UNDP</span></div></div>
        {[
          ['المباني','buildings',Building2,'OSM'],['عناصر الطرق','roads',Route,'OSM'],
          ['نقاط نفايات مسجلة','waste_points',MapPin,'OSM'],['استعمالات الأراضي','landuse',Layers,'GeoMOLG']
        ].map(([title,n,Icon,source])=><div className="overview-stat" key={n}><div><span>{title}</span><strong dir="ltr">{number(count(n))}</strong><small>{source}</small></div><Icon className="stat-icon" size={23}/></div>)}
      </section>
      <section className="quick-panel" aria-label="التحليلات السريعة">
        <div className="quick-heading"><Sparkles size={18}/><strong>تحليل سريع</strong><label className="quick-radius">المسافة <select value={radius} onChange={e=>setRadius(+e.target.value)} disabled={busy}>{[50,100,150,200,250,300,350,400,450,500].map(v=><option key={v} value={v}>{v} م</option>)}</select></label></div>
        <div className="quick-grid">{quick.map(({label,note,icon:Icon,prompt})=><button key={label} disabled={busy} className="quick-tool" onClick={()=>ask(prompt)}><span className="quick-icon"><Icon size={21}/></span><span><strong>{label}</strong><small>{note}</small></span></button>)}</div>
      </section>
      <main className="layout">
        <aside className="side">
          <section className="panel chat-panel">
            <div className="panel-heading"><div className="section-heading"><div className="section-icon"><MessageCircle size={21}/></div><div><h2>المساعد الذكي</h2><p>اسأل بالعربية وحلّل على الخريطة</p></div></div><button className="icon-button" title="محادثة جديدة" aria-label="محادثة جديدة" onClick={newChat} disabled={busy}><RotateCcw size={18}/></button></div>
            <div className="messages" ref={chatScroll} role="log" aria-live="polite">{messages.map((m,i)=><div key={i} className={'message '+m.role}><span className="message-label">{m.role==='assistant'?'المساعد':'أنت'}</span>{m.text}</div>)}{busy&&<div className="working"><Loader2 size={17}/> جارٍ تنفيذ التحليل...</div>}</div>
            <form className="chat-form" onSubmit={e=>{e.preventDefault();if(!busy&&question.trim()){ask(question);setQuestion('');}}}><input aria-label="سؤالك" maxLength={2000} value={question} onChange={e=>setQuestion(e.target.value)} placeholder="اكتب سؤالك هنا..."/><button aria-label="إرسال السؤال" disabled={busy||!question.trim()}><Send size={19}/></button></form>
            {result&&<div className="tool-meta"><span className="tool-dot"/><span>{MODES[result.assistant_mode]||result.assistant_mode} {result.transport?' · MCP':''}</span></div>}
            {error&&<div className="error" role="alert">{error}</div>}
          </section>
          <section className="panel tools-panel">
            <div className="tabs" role="group" aria-label="أدوات الخريطة">{[['layers','الطبقات',Layers],['analysis','تحليلات',BarChart3],['area','التحديد',MapPin]].map(([id,label,Icon])=><button key={id} aria-pressed={tab===id} className={tab===id?'active':''} onClick={()=>setTab(id)}><Icon size={17}/>{label}</button>)}</div>
            <div className="tools-body">
              {tab==='layers'&&<><div className="layer-summary"><span>الطبقات المتاحة</span><span>{Object.values(visible).filter(Boolean).length} ظاهرة</span></div>
                {Object.entries(LAYERS).map(([n,layer])=><div className="layer-row" key={n}><label><input type="checkbox" checked={!!visible[n]} onChange={e=>setVisible(v=>({...v,[n]:e.target.checked}))}/><i className="layer-swatch" style={{background:layer.color}}/>{layer.label}</label>{layerErrors[n]&&visible[n]?<button className="retry-layer" onClick={()=>loadLayer(n)} title="إعادة تحميل">إعادة</button>:<b dir="ltr">{number(count(n))}</b>}</div>)}</>}
              {tab==='analysis'&&<><div className="range-heading"><label htmlFor="radius-slider">مسافة التحليل</label><strong>{radius} متر</strong></div><input id="radius-slider" type="range" min="50" max="500" step="50" value={radius} onChange={e=>setRadius(+e.target.value)} disabled={busy}/><div className="range-labels"><span>50 م</span><span>500 م</span></div><div className="actions">
                <button className="btn primary" disabled={busy} onClick={()=>ask(quick[0].prompt)}>تحليل القرب</button>
                <button className="btn" disabled={busy} onClick={()=>ask(quick[1].prompt)}>ترشيح المواقع</button>
                <button className="btn" disabled={busy} onClick={()=>ask('مساحات استعمالات الأراضي')}>استعمالات الأراضي</button>
                <button className="btn" disabled={busy} onClick={()=>ask('كم عدد الأسر والمساكن في رام الله 2017؟')}>الأسر والمساكن</button>
                <button className="btn" disabled={busy} onClick={()=>ask('ما مساحة منطقة الدراسة؟')}>مساحة الدراسة</button>
                <button className="btn" disabled={busy} onClick={()=>ask('ما كثافة المباني؟')}>كثافة المباني</button>
                <button className="btn" disabled={busy||!point} onClick={()=>ask('ما استعمال الأرض في النقطة المحددة؟')}>استعمال الأرض عند النقطة</button>
                <button className="btn" disabled={busy||!point} onClick={()=>ask('أقرب طريق')}>أقرب طريق</button>
              </div>{!point&&<p className="section-note">حدد نقطة على الخريطة لتفعيل استعلامات النقطة.</p>}</>}
              {tab==='area'&&<><p className="section-note">انقر على الخريطة لتحديد نقطة، أو ابدأ رسم مضلع بالنقر على رؤوسه.</p><div className="actions"><button className="btn primary" disabled={busy} onClick={()=>{clearSelection();setDrawing(true);}}>رسم منطقة</button>{drawing&&<button className="btn" disabled={busy} onClick={finish}>إنهاء الرسم ({vertices.length})</button>}<button className="btn" disabled={busy} onClick={clearSelection}>إلغاء التحديد</button></div><p className="selection-note">{area?'منطقة مخصصة':drawing?'جاري رسم منطقة':'كامل منطقة الدراسة'} {point&&<bdi>{point.lat.toFixed(5)}, {point.lon.toFixed(5)}</bdi>}</p></>}
            </div>
          </section>
        </aside>
        <section className={'panel map-panel '+(focused?'map-focused':'')}>
          <div className="map-heading"><div className="section-heading"><div className="section-icon"><MapIcon size={22}/></div><div><h2>الخريطة التفاعلية</h2><p>{drawing?'انقر لإضافة رؤوس المضلع':area?'منطقة مخصصة':point?'نقطة محددة':'منطقة دراسة رام الله'}</p></div></div>
            <div className="map-actions">
              <button className="btn" onClick={()=>command('study')} title="عرض كامل منطقة الدراسة"><LocateFixed size={17}/><span>مركز الخريطة</span></button>
              <button className="btn" disabled={busy} onClick={reset} title="إعادة ضبط الخريطة والنتائج"><RotateCcw size={17}/><span>إعادة ضبط</span></button>
              <button className="btn primary" onClick={()=>setFocused(f=>!f)}>{focused?<Minimize2 size={17}/>:<Maximize2 size={17}/>}<span>{focused?'إنهاء العرض':'تكبير الخريطة'}</span></button>
            </div>
          </div>
          <div className="map-wrap">
            <MapContainer center={[31.904,35.203]} zoom={13} className="map" preferCanvas>
              <MapControl boundary={layers.ramallah_boundary} result={result} viewCommand={viewCommand} focused={focused}/>
              {basemap&&<TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"/>}
              <Picker drawing={drawing} onClick={clickMap}/>
              {Object.entries(layers).filter(([n])=>visible[n]).map(([n,g])=><GeoJSON key={n} data={g} style={f=>layerStyle(n,f)} pointToLayer={(f,ll)=>layerPoint(n,f,ll)} onEachFeature={(f,l)=>{const p=f.properties||{};popup(l,[[LAYERS[n].label,p.designation||p.amenity||p.highway||p.building_count||'عنصر مسجل']]);}}/>)}
              {vertices.length>1&&<Polygon positions={vertices} pathOptions={{color:'#0ea5e9',dashArray:'5 5',fillOpacity:.12}}/>}
              {point&&<Marker position={[point.lat,point.lon]} icon={L.divIcon({className:'selected-pin',html:'<span></span>',iconSize:[18,18],iconAnchor:[9,9]})}/>}
              {showResult&&data.buffer_geojson&&<GeoJSON key={'buf'+messages.length} data={data.buffer_geojson} style={{color:'#0ea5e9',weight:2,fillOpacity:.13}}/>}
              {showResult&&data.coverage_geojson&&<GeoJSON key={'cov'+messages.length} data={data.coverage_geojson} style={f=>({color:f.properties.covered?'#16a34a':'#dc2626',weight:1,fillOpacity:.4})} onEachFeature={(f,l)=>popup(l,[['الحالة',f.properties.covered?'ضمن النطاق':'خارج النطاق'],['أقرب نقطة (م)',f.properties.nearest_m]])}/>}
              {showResult&&data.geojson&&<GeoJSON key={'result'+messages.length} data={data.geojson} style={f=>routeActive?{color:'#2563eb',weight:5,opacity:.94}:f.properties?.building_count!=null?layerStyle('building_density',f):{color:'#0891b2',weight:2,fillOpacity:.16}} pointToLayer={(f,ll)=>layerPoint('waste_points',f,ll)} onEachFeature={(f,l)=>{if(routeActive)popup(l,[['المحطة',f.properties?.to],['طول المقطع (م)',f.properties?.leg_m]]);}}/>}
              {showResult&&data.candidates_geojson&&<GeoJSON key={'cand'+messages.length} data={data.candidates_geojson} pointToLayer={(f,ll)=>numberedPoint(f,ll,routeActive?data.rows:undefined)}/>}
            </MapContainer>
            <div className="map-floating"><button className="map-float-btn" aria-pressed={basemap} onClick={()=>setBasemap(b=>!b)}>{basemap?<Eye size={16}/>:<EyeOff size={16}/>}<span>خريطة الأساس</span></button>{hasMapResult&&<><button className="map-float-btn" aria-pressed={showResult} onClick={()=>setShowResult(v=>!v)}>{showResult?<Eye size={16}/>:<EyeOff size={16}/>}<span>طبقة النتائج</span></button><button className="map-float-btn" onClick={()=>{setShowResult(true);command('result');}}><Navigation size={15}/><span>تقريب النتيجة</span></button></>}</div>
            {busy&&<div className="map-working"><Loader2 size={19}/> جارٍ تنفيذ التحليل</div>}
            {result&&hasMapResult&&showResult&&<div className="map-result-badge"><span className="dot green"/>{TOOLS[result.tool]||result.tool}{data.total_buildings!==undefined&&<bdi>{number(data.covered_buildings)} / {number(data.total_buildings)} · {data.coverage_percent==null?'—':number(data.coverage_percent)+'%'}</bdi>}{data.candidate_count!==undefined&&<span>{routeActive?number(data.visited_count)+' محطة · '+number(data.network_distance_m/1000)+' كم':number(data.candidate_count)+' مواقع'}</span>}</div>}
          </div>
          <div className="map-bottom"><div className="legend">{mapLegend.filter(([, ,v])=>v).map(([c,l])=><span key={l}><i className="dot" style={{background:c}}/>{l}</span>)}</div>{result&&<button className="text-button" onClick={()=>{setFocused(false);setTimeout(()=>resultRef.current?.scrollIntoView({behavior:'smooth',block:'start'}),60);}}>عرض النتائج <ArrowDown size={15}/></button>}</div>
          <div className="map-footer" dir="ltr">© OpenStreetMap contributors · GeoMOLG · UNDP · PCBS</div>
        </section>
      </main>
      <Results result={result} resultRef={resultRef}/>
      <footer><Info size={17}/><span>مشروع أكاديمي — سجل OSM يتضمن سلة صغيرة واحدة ولا يمثل جرد البلدية. نتائج القرب ليست تغطية خدمة فعلية، والمواقع والمسارات المقترحة تحتاج تحققاً ميدانياً.</span></footer>
    </div>
  </div>;
}
