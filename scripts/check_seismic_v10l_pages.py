"""Smoke-test every V1.0L page using Streamlit AppTest."""
from pathlib import Path
from streamlit.testing.v1 import AppTest
def main():
    for path in sorted(Path("pages").glob("*.py")):
        if not 282<=int(path.name.split("_")[0])<=291:continue
        app=AppTest.from_file(str(path.resolve()),default_timeout=45).run()
        if app.exception:raise RuntimeError(f"{path}: {app.exception}")
        print(f"PASS {path.name}")
if __name__=="__main__":main()
