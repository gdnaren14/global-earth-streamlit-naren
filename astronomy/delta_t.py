def delta_t(t):
    return ((t.tt.jd1-t.ut1.jd1)+(t.tt.jd2-t.ut1.jd2))*86400
