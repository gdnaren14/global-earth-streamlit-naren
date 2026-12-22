from pathlib import Path
from streamlit.testing.v1 import AppTest
if __name__=="__main__":
    for p in sorted(Path("pages").glob("*.py")):
        n=p.stem.split("_")[0]
        if not n.isdigit() or not 238<=int(n)<=249:continue
        a=AppTest.from_file(str(p.resolve()),default_timeout=45).run()
        assert not a.exception,(p,[x.message for x in a.exception])
        assert not a.error,(p,[x.value for x in a.error])
        print(p.name,"PASS",flush=True)
