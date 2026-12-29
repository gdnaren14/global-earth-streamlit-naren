from pathlib import Path
import sys,logging
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from streamlit.testing.v1 import AppTest
logging.disable(logging.CRITICAL)
root=Path(__file__).resolve().parents[1];fail=[]
for path in sorted((root/"pages").glob("*.py")):
 if not path.name.split("_")[0].isdigit() or not 413<=int(path.name.split("_")[0])<=424:continue
 try:
  t=AppTest.from_file(str(path),default_timeout=60).run()
  assert not t.exception,[a.message for a in t.exception];assert not t.error,[a.value for a in t.error]
  print(path.name,"PASS",flush=True)
 except Exception as e:print(path.name,"FAIL",str(e),flush=True);fail.append(path.name)
t=AppTest.from_file(str(root/"app.py"),default_timeout=60).run()
assert not t.exception,[a.message for a in t.exception];assert any(str(m.value)=="240" for m in t.metric),list(t.metric)
print("Root navigation 240 pages registered",flush=True)
if fail:raise SystemExit(1)
