from pathlib import Path
from streamlit.testing.v1 import AppTest
if __name__=="__main__":
    root=Path(__file__).resolve().parents[1]
    for p in sorted((root/"pages").glob("*.py")):
        if not 325<=int(p.stem.split("_")[0])<=334:continue
        a=AppTest.from_file(str(p),default_timeout=60).run()
        if a.exception:raise RuntimeError(f"{p.name}: {a.exception}")
        if p.stem.startswith("329_"):
            a.button[0].click().run()
            if a.exception or a.error:raise RuntimeError(f"Response interaction failed: {a.exception} {a.error}")
            print("PASS instrument correction interaction",flush=True)
        print("PASS",p.name,flush=True)
