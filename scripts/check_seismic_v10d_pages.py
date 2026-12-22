from pathlib import Path
from streamlit.testing.v1 import AppTest
for p in sorted(Path("pages").glob("*.py")):
    prefix=p.stem.split("_")[0]
    if prefix.isdigit() and 190<=int(prefix)<=201:
        a=AppTest.from_file(str(p.resolve()),default_timeout=45).run()
        if a.exception or a.error:
            raise AssertionError((str(p),[x.message for x in a.exception],[x.value for x in a.error]))
        print(p.name,"PASS",flush=True)
