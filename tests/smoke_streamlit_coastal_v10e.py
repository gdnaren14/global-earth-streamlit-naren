from pathlib import Path
import sys,logging
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from streamlit.testing.v1 import AppTest
logging.disable(logging.CRITICAL)
root=Path(__file__).resolve().parents[1];fail=[]
for n in range(425,437):
    path=next((root/"pages").glob(f"{n}_*.py"))
    try:
        t=AppTest.from_file(str(path),default_timeout=60).run()
        assert not t.exception,[a.message for a in t.exception];assert not t.error,[a.value for a in t.error]
        print(path.name,"PASS",flush=True)
    except Exception as ex:fail.append(n);print(path.name,"FAIL",ex,flush=True)
t=AppTest.from_file(str(root/"app.py"),default_timeout=60).run()
assert not t.exception,[a.message for a in t.exception]
assert any(str(m.value)=="252" for m in t.metric),list(t.metric)
print("Root navigation 252 pages registered",flush=True)
if fail:raise SystemExit(1)
