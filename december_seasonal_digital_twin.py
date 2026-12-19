from datetime import date
from solar_declination import declination
from winter_solstice import daylight,daily_radiation
from cyclone_coriolis import coriolis
from cyclone_monsoon import season
from itcz_migration import idealized_latitude
def snapshot(day,lat):
    n=day.timetuple().tm_yday; d=declination(n)
    return dict(date=day.isoformat(),latitude=lat,declination=d,daylight_hours=daylight(lat,d),toa_w_m2=daily_radiation(lat,d),coriolis_s=coriolis(lat),idealized_itcz=idealized_latitude(n),season=season(day.month))
if __name__=='__main__':
    import argparse,json
    p=argparse.ArgumentParser(); p.add_argument('--date',default='2025-12-21'); p.add_argument('--lat',type=float,default=13); a=p.parse_args(); print(json.dumps(snapshot(date.fromisoformat(a.date),a.lat),indent=2))
