"""Run from repository root; no real-time network access during these tests."""
from pathlib import Path
import sys
from streamlit.testing.v1 import AppTest
root=Path(__file__).resolve().parents[1]
errors=[]
for n in range(746,758):
 files=list((root/'pages').glob(f'{n}_*.py'))
 if len(files)!=1:errors.append((n,'expected one page'));continue
 try:
  at=AppTest.from_file(str(files[0]),default_timeout=120).run()
  exc=[x.message for x in at.exception]
  if exc or not at.title:errors.append((n,exc or ['No title']))
  print(n,'PASS' if not exc and at.title else 'FAIL',exc,flush=True)
 except Exception as e:errors.append((n,str(e)))
try:
 at=AppTest.from_file(str(root/'app.py'),default_timeout=120).run()
 exc=[x.message for x in at.exception]
 if exc:errors.append(('home',exc))
 else:print('Home navigation PASS',flush=True)
except Exception as e:errors.append(('home',str(e)))
print('Failures:',errors);sys.exit(bool(errors))
