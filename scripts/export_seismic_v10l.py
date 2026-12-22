from live_engine.seismic_v10l.terrain import ROOT
from live_engine.seismic_v10l.kml import terrain_kmz,depths_kml
def main():
    dest=ROOT/"google_earth/seismic_v10l";dest.mkdir(parents=True,exist_ok=True)
    (dest/"terrain_overlay.kmz").write_bytes(terrain_kmz())
    (dest/"regional_historical_depths.kml").write_bytes(depths_kml())
if __name__=="__main__":main()
