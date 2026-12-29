from pathlib import Path
from streamlit.testing.v1 import AppTest
from unittest.mock import patch
from live_engine.coastal_v10n import providers as p,exports
root=Path.cwd();count=0
def check(at,tag):
    bad=[x.message for x in at.exception]+[x.value for x in at.error]
    print(tag,'errors',bad,flush=True)
    if bad:raise RuntimeError(str(bad))
def rerun(at,tag):
    global count
    at.run();check(at,tag);count+=1
for n in range(533,545):
    f=next(root.glob(f'pages/{n}_*.py'));at=AppTest.from_file(str(f),default_timeout=100).run();check(at,f.name)
    if n==533:
        at.selectbox[0].set_value('oxygen');rerun(at,'Oxygen selection')
        at.selectbox[1].set_value('Arabian Sea window (45–80°E, 0–30°N)');rerun(at,'Regional oxygen')
        at.selectbox[2].set_value(500);rerun(at,'Depth selection')
    if n==534:
        at.number_input[1].set_value(8.0);rerun(at,'pH ratio')
    if n==536:
        at.radio[0].set_value('Mapped dissolved inorganic carbon (µmol/kg)');rerun(at,'DIC')
    if n==537:
        at.slider[0].set_value(0.);rerun(at,'Zero gas transfer')
    if n==538:
        at.slider[0].set_value(365);rerun(at,'Full year scenario')
    if n==540:
        at.selectbox[0].set_value('Arabian Sea window (45–80°E, 0–30°N)');rerun(at,'Nitrate Arabian')
        at.selectbox[1].set_value(1000);rerun(at,'Nitrate 1000')
    if n==543:
        at.selectbox[0].set_value(500);rerun(at,'OMZ depth')
        at.select_slider[0].set_value(70.5);rerun(at,'OMZ longitude')
    if n==544:
        with patch.object(p,'refresh_mooring',return_value={'valid_through':'2025-08-21'}),patch.object(exports,'generate'):
            at.button[0].click();rerun(at,'Mock refresh')
        at.checkbox[0].check();rerun(at,'Integrated field')
print('Interaction reruns',count,flush=True)
at=AppTest.from_file(str(root/'app.py'),default_timeout=100).run();check(at,'Home')
print('Home metrics',[(x.label,x.value) for x in at.metric], 'coastal',[x.value for x in at.success if 'coastal' in x.value],flush=True)
assert any(x.value=='360' for x in at.metric) and any('175 coastal' in x.value for x in at.success)
