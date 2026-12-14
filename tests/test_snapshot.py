import unittest,csv
from pathlib import Path
import geopandas as gpd
from backend.app.assistant import route
from backend.app.rag import search_documents
ROOT=Path(__file__).resolve().parents[1]/'data/processed'
class Snapshot(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
    cls.b=gpd.read_file(ROOT/'ramallah/buildings.geojson').to_crs(28191)
    cls.w=gpd.read_file(ROOT/'ramallah/waste_points.geojson').to_crs(28191)
    cls.a=gpd.read_file(ROOT/'ramallah_boundary.geojson').to_crs(28191)
    cls.l=gpd.read_file(ROOT/'ramallah/landuse.geojson').to_crs(28191)
    cls.r=gpd.read_file(ROOT/'ramallah/roads.geojson').to_crs(28191)
 def test_counts(self): self.assertEqual([len(x) for x in (self.b,self.w,self.a,self.l,self.r)],[3992,1,1,2090,1154])
 def test_valid(self): self.assertTrue(all(x.is_valid.all() and not x.is_empty.any() for x in (self.b,self.w,self.a,self.l,self.r)))
 def test_area(self): self.assertAlmostEqual(self.a.area.sum()/1e6,18.14,places=2)
 def test_buffer(self): self.assertEqual(int(self.b.intersects(self.w.buffer(200,resolution=8).union_all()).sum()),116)
 def test_landuse(self): self.assertAlmostEqual(100*self.l.union_all().area/self.a.area.sum(),97.93,places=2)
 def test_grid(self):
    p=self.b.representative_point();counts=(p.x//250).groupby([p.x//250,p.y//250]).size();self.assertEqual((len(counts),counts.sum(),counts.max()),(221,3992,126))
 def test_population(self):
    with (ROOT/'pcbs_population.csv').open(encoding='utf8') as f: rr=list(csv.DictReader(f))
    self.assertEqual(len(rr),10);self.assertEqual(rr[-1]['population'],'46528')
 def test_routing(self):
    self.assertEqual(route('اقترح مواقع حاويات ضمن 200 متر')[0],'analyze_candidate_sites')
    self.assertEqual(route('كم عدد سكان رام الله 2026؟')[1]['year'],2026)
    self.assertEqual(route('وماذا عن 2020؟',{'tool':'pcbs_indicator'})[1]['year'],2020)
    self.assertEqual(route('كم سكان نابلس؟')[0],None)
    self.assertEqual(route('ضمن 300 متر',{'tool':'analyze_waste_coverage'})[1]['radius_m'],300)
 def test_rag(self):
    self.assertTrue(search_documents('ما توصيات خطة البلدية بشأن مسارات الجمع؟'))
    self.assertEqual(search_documents('ما قانون استيراد السيارات الكهربائية؟'),[])
