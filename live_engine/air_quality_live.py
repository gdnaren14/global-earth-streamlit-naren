"""CAMS authorized acquisition/import; never fabricate absent concentration fields."""
from ._core import cams,decode
from ._core.store import publish,read_field
from ._core.grid import sha256
TEST_HASH="79a79588841e0803cb2ac01f0b7656279ed592fe03af8399bb2a61e06db24284"
SOURCE="https://ads.atmosphere.copernicus.eu/datasets/cams-global-atmospheric-composition-forecasts"
def import_grib(path,root,resolution=1):
    if sha256(path)==TEST_HASH:raise ValueError("Bundled synthetic CAMS fixture cannot enter real provider store")
    return publish(root,decode.decode_grib(path,"cams",resolution,SOURCE))
def acquire(request_file,path,root,resolution=1):
    cams.retrieve(request_file,path)
    return import_grib(path,root,resolution)
def read(root,field):
    if field not in ("pm25","pm10"):raise ValueError("Expected PM2.5 or PM10")
    return read_field(root,field)
