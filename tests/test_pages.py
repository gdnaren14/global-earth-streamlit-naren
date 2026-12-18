import unittest
from pathlib import Path
from streamlit.testing.v1 import AppTest
ROOT=Path(__file__).resolve().parents[1]
class TestPages(unittest.TestCase):
    def test_home(self):
        a=AppTest.from_file(str(ROOT/"app.py")).run(timeout=45)
        self.assertFalse(a.exception)
    def test_pages(self):
        for p in sorted((ROOT/"pages").glob("*.py")):
            with self.subTest(page=p.name):
                a=AppTest.from_file(str(p)).run(timeout=45)
                self.assertFalse(a.exception)
                self.assertFalse(a.error)
                self.assertTrue(a.title)
if __name__=="__main__":unittest.main()
