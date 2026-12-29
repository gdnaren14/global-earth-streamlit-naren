import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.eqsat_v10b import gnss,ROOT
from live_engine.eqsat_v10b.exports import stations_kml,gnss_network
if __name__=='__main__':
    status=gnss.publish()
    print(status)
    results={r['station']:{'type':'Station daily data status, not displacement',**r} for r in status}
    gnss.atomic(ROOT/'google_earth/eqsat_v10b/gnss_stations.kml',stations_kml(gnss.STATIONS,results))
    gnss.atomic(ROOT/'google_earth/eqsat_v10b/gnss_network.kml',gnss_network())
