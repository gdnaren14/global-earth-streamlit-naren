from pathlib import Path
from streamlit.testing.v1 import AppTest
from unittest.mock import patch
from live_engine.coastal_v10p import providers as p
root=Path.cwd();n=0
def check(at,tag):
    errors=[x.message for x in at.exception]+[x.value for x in at.error]
    print(tag,'errors',errors,flush=True)
    if errors:raise RuntimeError(str(errors))
def run(at,tag):
    global n
    check(at.run(),tag);n+=1
for i in range(557,569):
    f=next(root.glob(f'pages/{i}_*.py'));at=AppTest.from_file(str(f),default_timeout=120).run();check(at,f.name)
    if i==557:
        at.selectbox[0].set_value('2026-12-17');run(at,'Overview date')
    if i in (558,559):
        at.select_slider[0].set_value(90);run(at,'Extent range')
        at.multiselect[0].set_value([2010,2020]);run(at,'Extent compare')
    if i==560:
        at.radio[0].set_value('Antarctic');run(at,'Concentration south')
        at.selectbox[0].set_value('2026-12-19');run(at,'Concentration date')
    if i==561:
        at.radio[0].set_value('volume');run(at,'Model volume')
        at.radio[1].set_value('Monthly mean');run(at,'Monthly aggregation')
    if i==562:
        at.radio[0].set_value('Percentage of reported age classes');run(at,'Age percentage')
    if i==563:
        at.selectbox[0].set_value('ALA');run(at,'Glacier Alaska')
        at.slider[0].set_value(2000);run(at,'Glacier year')
    if i==566:
        at.radio[1].set_value('anomaly_c');run(at,'Polar SST anomaly')
        at.radio[0].set_value('Antarctic');run(at,'Polar temperature south')
    if i==567:
        at.radio[0].set_value('Antarctic');run(at,'Southern trends')
        at.selectbox[0].set_value(3);run(at,'March trends')
    if i==568:
        with patch.object(p,'refresh_all',return_value={'extent':{'ok':True,'detail':'mock validated'}}):
            at.button[0].click();run(at,'Mock update')
        at.radio[0].set_value('Ice sheet history');run(at,'Combined history')
print('Interaction reruns',n,flush=True)
at=AppTest.from_file(str(root/'app.py'),default_timeout=120).run();check(at,'Home')
print('Home metrics',[(x.label,x.value) for x in at.metric],'coastal',[x.value for x in at.success if 'coastal' in x.value],flush=True)
assert any(x.value=='384' for x in at.metric) and any('199 coastal' in x.value for x in at.success)
