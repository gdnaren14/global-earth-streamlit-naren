"""Session-local flood archive database. Uploaded data are never persisted on the server."""
import sqlite3,tempfile
from pathlib import Path
import pandas as pd
from .satellite import history
COLS=["event","date_utc","region","method","source","mapped_water_km2","valid_coverage_km2"]
def normalize(d):
    d=history(d[COLS]);d["date_utc"]=d.date_utc.dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    return d
def query(d,start,end,search=""):
    d=normalize(d)
    if str(start)>str(end):raise ValueError("Date range reversed")
    term=str(search).strip().casefold()
    with sqlite3.connect(":memory:") as c:
        d.to_sql("flood_archive",c,index=False)
        # Date and literal substring queries are bound parameters, not SQL interpolation.
        return pd.read_sql_query("""SELECT * FROM flood_archive
           WHERE substr(date_utc,1,10) BETWEEN ? AND ?
           AND instr(lower(event || ' ' || region || ' ' || method || ' ' || source), ?) > 0
           ORDER BY date_utc,region""",c,params=(str(start),str(end),term))
def db_bytes(d):
    d=normalize(d)
    with tempfile.TemporaryDirectory() as td:
        f=Path(td)/"flood_archive.sqlite"
        with sqlite3.connect(f) as c:
            d.to_sql("flood_archive",c,index=False);c.execute("CREATE INDEX ix_archive_date ON flood_archive(date_utc)")
        return f.read_bytes()
