from live_engine.seismic_mining_v10b.evidence import ROOT
from live_engine.seismic_mining_v10b.exports import public_kmz
if __name__=="__main__":
    p=ROOT/"google_earth/seismic_mining_v10b/regional_evidence_overview.kmz"
    p.write_bytes(public_kmz());print(p)
