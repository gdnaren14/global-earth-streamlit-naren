"""Optional re-acquisition of two historical SST fields and WOA reference climatology."""
from live_engine.coastal_v10g import providers as p
def main():
    for name,obj in (("upwelling",p.fetch_upwelling()),("salinity_climatology",p.parse_woa(p.download(p.woa_url())))):
        p.save(name,obj,p.DATA/"latest");print(name,len(obj["rows"]))
if __name__=="__main__":main()
