from live_engine.seismic_mining.records import ROOT
from live_engine.seismic_mining.exports import snapshot_kmz
if __name__=="__main__":
    p=ROOT/"google_earth/seismic_mining/mining_evidence_review.kmz"
    p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(snapshot_kmz())
    print(p)
