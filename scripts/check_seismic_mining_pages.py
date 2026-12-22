"""Run all 15 new page entrypoints with Streamlit AppTest."""
from pathlib import Path
from streamlit.testing.v1 import AppTest
if __name__=="__main__":
    for p in sorted((Path(__file__).resolve().parents[1]/"pages").glob("*.py")):
        if not 310<=int(p.stem.split("_")[0])<=324:continue
        a=AppTest.from_file(str(p),default_timeout=45).run()
        if a.exception:raise RuntimeError(f"{p.name}: {a.exception}")
        print("PASS",p.name,flush=True)
