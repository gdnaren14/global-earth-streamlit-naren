"""Fetch one public catalogue result and generate its public KML. On fetch/validation failure leave previous files intact."""
from live_engine.seismic_v10k.catalogue import ROOT,fetch,publish,atomic_write
from live_engine.seismic_v10k.exports import latest_kml
def main():
    s=fetch()
    kml=latest_kml(s)
    publish(s)
    atomic_write(ROOT/"google_earth/seismic_v10k/usgs_regional_latest_snapshot.kml",kml)
    print(f"Published {len(s['events'])} reported events; retrieval {s['retrieved_utc']}; capped={s['truncated_or_at_limit']}")
if __name__=="__main__":main()
