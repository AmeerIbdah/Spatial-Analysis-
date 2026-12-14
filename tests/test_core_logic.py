import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app.coverage_rules import classify_distance

class CoverageTests(unittest.TestCase):
    def test_inside(self): self.assertTrue(classify_distance(120,200))
    def test_outside(self): self.assertFalse(classify_distance(250,200))
    def test_boundary(self): self.assertTrue(classify_distance(200,200))
    def test_zero(self): self.assertTrue(classify_distance(0,200))
    def test_negative(self):
        with self.assertRaises(ValueError): classify_distance(-1,200)

if __name__=="__main__": unittest.main()
