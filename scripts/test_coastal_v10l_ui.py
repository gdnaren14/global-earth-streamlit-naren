from pathlib import Path
from streamlit.testing.v1 import AppTest
from unittest.mock import patch
from live_engine.coastal_v10l import providers as p,exports
root=Path.cwd();count=0
def check(at,tag):
 bad=[x.message for x in at.exception]+[x.value for x in at.error];print(tag,'errors',bad,flush=True)
 if bad:raise RuntimeError(str(bad))
def rerun(at,tag):
 global count
 at.run();check(at,tag);count+=1
for n in range(509,521):
 f=next(root.glob(f'pages/{n}_*.py'));at=AppTest.from_file(str(f),default_timeout=100).run();check(at,f.name)
 if n==509:at.selectbox[0].set_value(2020);rerun(at,'Annual year change')
 if n==510:at.selectbox[0].set_value(2023);rerun(at,'CMFRI year')
 if n==512:at.selectbox[0].set_value('global');rerun(at,'Global chlorophyll');at.slider[2].set_value(0.0);rerun(at,'No light')
 if n==515:at.slider[0].set_value(365);rerun(at,'Foodweb long run');at.slider[3].set_value(1.0);rerun(at,'Full predation')
 if n==517:at.selectbox[0].set_value('india');rerun(at,'India range')
 if n==518:at.selectbox[1].set_value(1000);rerun(at,'Oxygen depth');at.radio[0].set_value('mg/L (approx.)');rerun(at,'Oxygen units')
 if n==519:at.selectbox[0].set_value('WLD');rerun(at,'World timeline')
 if n==520:
  with patch.object(p,'refresh_sst',return_value={'valid_through':'2026-12-22'}),patch.object(exports,'generate'):
   at.button[0].click();rerun(at,'Mocked successful refresh')
print('Interaction reruns',count,flush=True)
at=AppTest.from_file(str(root/'app.py'),default_timeout=100).run();check(at,'Home')
print('Home metrics',[(x.label,x.value) for x in at.metric], 'coastal',[x.value for x in at.success if 'coastal' in x.value],flush=True)
assert any(x.value=='336' for x in at.metric) and any('151 coastal' in x.value for x in at.success)
