from pathlib import Path
from streamlit.testing.v1 import AppTest
for p in sorted(Path("pages").glob("*.py")):
 n=p.stem.split("_")[0]
 if n.isdigit() and 214<=int(n)<=225:
  a=AppTest.from_file(str(p.resolve()),default_timeout=60).run()
  if a.exception or a.error:raise AssertionError((str(p),[x.message for x in a.exception],[x.value for x in a.error]))
  print(p.name,"PASS",flush=True)
