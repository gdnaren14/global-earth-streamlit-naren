from pathlib import Path
import sys,logging
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from streamlit.testing.v1 import AppTest
logging.disable(logging.CRITICAL)
ROOT=Path(__file__).resolve().parents[1]
fail=[]
for path in sorted((ROOT/"pages").glob("*.py")):
 if not 388<=int(path.name.split("_")[0])<=400:continue
 try:
  t=AppTest.from_file(str(path),default_timeout=60).run()
  assert not t.exception,[a.message for a in t.exception]
  assert not t.error,[a.value for a in t.error]
  print(path.name,"PASS",flush=True)
 except Exception as exc:
  print(path.name,"FAIL",str(exc),flush=True);fail.append(path.name)
t=AppTest.from_file(str(ROOT/"app.py"),default_timeout=60).run()
assert not t.exception,[a.message for a in t.exception]
assert any("216" in str(m.value) for m in t.metric),list(t.metric)
print("Root navigation: 216 pages registered",flush=True)
if fail:raise SystemExit(1)
