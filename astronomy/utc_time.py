def utc(value):
    from astropy.time import Time
    return Time(value, scale='utc')
