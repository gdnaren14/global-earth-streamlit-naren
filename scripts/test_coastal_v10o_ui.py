from pathlib import Path
from streamlit.testing.v1 import AppTest
from unittest.mock import patch
from live_engine.coastal_v10o import providers as p,exports
root=Path.cwd();count=0
def check(at,tag):
    bad=[x.message for x in at.exception]+[x.value for x in at.error]
    print(tag,'errors',bad,flush=True)
    if bad:raise RuntimeError(str(bad))
def rerun(at,tag):
    global count
    at.run();check(at,tag);count+=1
for n in range(545,557):
    f=next(root.glob(f'pages/{n}_*.py'));at=AppTest.from_file(str(f),default_timeout=120).run();check(at,f.name)
    if n==545:
        at.selectbox[0].set_value('2026-12-17');rerun(at,'Earlier observation date')
        at.selectbox[1].set_value('Arabian Sea');rerun(at,'Regional event map')
    if n==546:
        at.radio[0].set_value('sst');rerun(at,'Absolute SST')
    if n==547:
        at.selectbox[1].set_value('Bay of Bengal');rerun(at,'Regional intensity')
    if n==548:
        at.selectbox[0].set_value('2026-12-18');rerun(at,'Earlier duration')
    if n==551:
        at.radio[0].set_value('roni');rerun(at,'RONI selector')
        at.slider[0].set_value((2000,2020));rerun(at,'Historical filter')
    if n==552:
        at.slider[0].set_value(2000);rerun(at,'IOD range')
    if n==553:
        at.selectbox[0].set_value('2026-12-21');rerun(at,'Arabian timeline')
    if n==555:
        at.selectbox[0].set_value('dmi');rerun(at,'DMI rainfall comparison')
        at.slider[0].set_value((2000,2020));rerun(at,'JJAS year filter')
    if n==556:
        with patch.object(p,'refresh_all',return_value={'Daily CRW/OISST':{'ok':True,'detail':'Validated mock'}}),patch.object(exports,'generate'):
            at.button[0].click();rerun(at,'Mock refresh')
        at.checkbox[0].check();rerun(at,'Integrated mini explorer')
print('Interaction reruns',count,flush=True)
at=AppTest.from_file(str(root/'app.py'),default_timeout=120).run();check(at,'Home')
print('Home metrics',[(x.label,x.value) for x in at.metric], 'coastal',[x.value for x in at.success if 'coastal' in x.value],flush=True)
assert any(x.value=='372' for x in at.metric) and any('187 coastal' in x.value for x in at.success)
