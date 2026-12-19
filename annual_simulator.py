import csv, argparse
from astronomy.gregorian_calendar import days
from astronomy.utc_time import utc
from astronomy.julian_date import julian_date
from astronomy.modified_julian_date import modified_julian_date
from astronomy.tai_time import tai
from astronomy.terrestrial_time import tt
from astronomy.barycentric_time import tdb
from astronomy.ut1_time import ut1
from astronomy.delta_t import delta_t

def rows(year):
    from astropy.utils import iers
    iers.conf.auto_download = False
    iers.conf.iers_degraded_accuracy = 'error'
    for d in days(year):
        t=utc(d.isoformat()+'T00:00:00')
        yield dict(date=d.isoformat(), utc=t.isot, jd_utc=julian_date(t), mjd_utc=modified_julian_date(t), tai=tai(t), tt=tt(t), tdb=tdb(t), ut1=ut1(t), delta_t_seconds=delta_t(t))

def main():
    p=argparse.ArgumentParser(); p.add_argument('--year',type=int,default=2024); p.add_argument('--output',default='annual.csv'); a=p.parse_args()
    data=list(rows(a.year))
    with open(a.output,'w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=data[0]); w.writeheader(); w.writerows(data)
if __name__=='__main__': main()
