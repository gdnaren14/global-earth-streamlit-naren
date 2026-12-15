import datetime as dt,math
from kml_core import add,line
from atmospheric_color import COLORS
def monthly(p,year):
    for m in range(1,13):
        start=dt.date(year,m,1); end=dt.date(year+(m==12),m%12+1,1); lat=10*math.sin(2*math.pi*((start.timetuple().tm_yday+14)-81)/365.2422)
        q=line(p,start.strftime('%B')+' idealized ITCZ',[(x,lat,1000) for x in range(-180,181,2)],COLORS['ITCZ']); t=add(q,'TimeSpan'); add(t,'begin',start.isoformat()); add(t,'end',end.isoformat()); q.remove(t); q.insert(1,t)
