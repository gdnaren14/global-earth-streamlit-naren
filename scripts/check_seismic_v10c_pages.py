"""Offline Streamlit AppTest smoke checks for all 12 new pages."""
from pathlib import Path
from streamlit.testing.v1 import AppTest
if __name__=="__main__":
    errors=[]
    for p in sorted(Path("pages").glob("*.py")):
        if not p.name[:3].isdigit() or not 178<=int(p.name[:3])<=189:continue
        app=AppTest.from_file(str(p.resolve()),default_timeout=45).run()
        if int(p.name[:3])==184 and not app.exception and not app.error:
            app.button[0].click().run(timeout=45)
        issues=[str(x.value) for x in list(app.exception)+list(app.error)]
        print(p.name,"PASS" if not issues else "FAIL "+str(issues),flush=True)
        if issues:errors.append((p.name,issues))
    if errors:raise SystemExit(1)
