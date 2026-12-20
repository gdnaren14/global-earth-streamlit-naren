"""Re-fetch one annual NASA OMNI2 file; preserve last valid archive on failures."""
import argparse,sys
from pathlib import Path
from datetime import datetime,timezone
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.nasa_omni_loader import ARCHIVE, fetch, read, save
def main():
    p=argparse.ArgumentParser();p.add_argument("--year",type=int,default=datetime.now(timezone.utc).year)
    a=p.parse_args();raw,rows,meta=fetch(a.year)
    path=ARCHIVE/"refreshed"/f"omni2_{a.year}.zip"
    if path.exists():
        try:
            _,old=read(path)
            if old["raw_sha256"]==meta["raw_sha256"]:
                print("Identical provider file; no commit needed.");return
        except Exception:pass
    save(path,raw,meta);print(path,meta["stats"])
if __name__=="__main__":main()
