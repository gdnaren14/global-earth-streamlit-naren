from pathlib import Path
from streamlit.testing.v1 import AppTest
from unittest.mock import patch
from live_engine.coastal_v10m import providers as p,exports
root=Path.cwd();count=0
def check(at,tag):
 bad=[x.message for x in at.exception]+[x.value for x in at.error];print(tag,'errors',bad,flush=True)
 if bad:raise RuntimeError(str(bad))
def rerun(at,tag):
 global count
 at.run();check(at,tag);count+=1
for n in range(521,533):
 f=next(root.glob(f'pages/{n}_*.py'));at=AppTest.from_file(str(f),default_timeout=100).run();check(at,f.name)
 if n==521:at.selectbox[0].set_value(1000);rerun(at,'Global threshold')
 if n==523:at.selectbox[0].set_value(10000);rerun(at,'Karnataka threshold empty')
 if n==524:
  at.selectbox[1].set_value(2020);rerun(at,'MPA year')
  at.selectbox[0].set_value('US inventory reference sites');rerun(at,'US inventory')
  at.selectbox[1].set_value('CA');rerun(at,'California reference points')
  at.selectbox[0].set_value('California boundary example');rerun(at,'California boundaries')
 if n==526:at.selectbox[0].set_value('IDN');rerun(at,'Mangrove country')
 if n==527:at.selectbox[0].set_value('seagrass_hal');rerun(at,'Halophila')
 if n==530:at.selectbox[0].set_value('coral');rerun(at,'Species group filter')
 if n==531:
  at.selectbox[0].set_value('WLD');rerun(at,'Coverage history world')
  at.number_input[2].set_value(1000.);rerun(at,'Inconsistent domain handling')
 if n==532:
  with patch.object(p,'refresh_mpa',return_value={'valid_through':'2025'}),patch.object(exports,'generate'):
   at.button[0].click();rerun(at,'Mock refresh')
print('Interaction reruns',count,flush=True)
at=AppTest.from_file(str(root/'app.py'),default_timeout=100).run();check(at,'Home')
print('Home metrics',[(x.label,x.value) for x in at.metric], 'coastal',[x.value for x in at.success if 'coastal' in x.value],flush=True)
assert any(x.value=='348' for x in at.metric) and any('163 coastal' in x.value for x in at.success)
