"""Seven-field CAMS transaction, provenance, isolated synthetic demo."""
from pathlib import Path
import os,tempfile
from . import cams_request
from .cams_catalog import SPECIES,COMPOSITION_FIELDS,SOURCE
from ._core import decode
from ._core.grid import sha256
from ._core.store import manifest,publish,read_field
ROOT=Path(__file__).resolve().parents[1]
FIXTURES=ROOT/"fixtures"
LEGACY_TEST_HASH="79a79588841e0803cb2ac01f0b7656279ed592fe03af8399bb2a61e06db24284"
# Frozen known fixture digests; appended by fixture build during release.
KNOWN_SYNTHETIC={LEGACY_TEST_HASH,
 "edb48f883f2f8f6517d9c4b5f18f77bf44442c136c9c46c7ba7e2e8253fb7aa2",
 "6559200522966a5435d5cbd6ae660cb0de98d410c68abc40bd8db02cbd897668"}

def reject_fixture(path):
    digest=sha256(path)
    if digest in KNOWN_SYNTHETIC:raise ValueError("Bundled synthetic CAMS fixture cannot enter provider store")
    # Also block local fixture-directory imports, even if regenerated.
    if FIXTURES.resolve() in Path(path).resolve().parents:raise ValueError("Fixture folder is for tests only")

def status(m):
    layers=m.get("layers",{})
    available=[k for k in COMPOSITION_FIELDS if k in layers]
    stamps={(layers[k]["meta"].get("run_time"),layers[k]["meta"].get("valid_time")) for k in available}
    batches={(layers[k]["meta"].get("raw_sha256"),layers[k]["meta"].get("grid_resolution_deg"),layers[k]["meta"].get("native_axis_sha256"),layers[k]["meta"].get("kind")) for k in available}
    return {"available":available,"missing":[k for k in COMPOSITION_FIELDS if k not in layers],
            "coherent":len(available)==len(COMPOSITION_FIELDS) and len(stamps)==1 and len(batches)==1,
            "times":sorted(stamps),"kind":m.get("kind")}

def decode_fields(path,resolution=1,req=None,kind="model"):
    kwargs={}
    if req is not None:
        run,valid=cams_request.times(req);kwargs={"expected_run":run,"expected_valid":valid}
    fields=decode.decode_grib(path,"cams_composition",resolution,SOURCE if kind=="model" else None,
                             kind=kind,**kwargs)
    if req is not None:
        for s in fields.values():s.meta["ads_request"]=cams_request.validate_request(req)
    return fields

def _check_publish(root,fields):
    m=manifest(root)
    if m.get("kind") not in (None,"model"):raise ValueError("Provider data cannot enter a synthetic store")
    run=next(iter(fields.values())).meta["run_time"]
    previous=[m["layers"][k]["meta"]["run_time"] for k in COMPOSITION_FIELDS if k in m["layers"]]
    if previous and run<max(previous):raise ValueError("Older CAMS run cannot replace latest; use a separate historical root")

def _publish(root,fields):
    _check_publish(root,fields)
    return publish(root,fields)

def import_grib(path,root,resolution=1,req=None):
    reject_fixture(path)
    fields=decode_fields(path,resolution,req)
    return _publish(root,fields)

def acquire(req,path,root,resolution=1,client=None):
    """Validate downloaded fields before replacing raw file or advancing manifest."""
    req=cams_request.validate_request(req)
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent,prefix=".cams-") as work:
        staged=Path(work)/"download.grib"
        cams_request.retrieve(req,staged,client)
        reject_fixture(staged)
        fields=decode_fields(staged,resolution,req)
        # Record the final raw filename (not random temporary staging path).
        for s in fields.values():s.meta["raw_filename"]=path.name
        _check_publish(root,fields)
        os.replace(staged,path)
        return _publish(root,fields)

def already_current(root,req,resolution):
    m=manifest(root);st=status(m)
    run,valid=cams_request.times(req)
    if m.get("kind")!="model" or not st["coherent"] or st["times"]!=[(run,valid)]:return False
    try:return all(read_field(root,k,m).meta["grid_resolution_deg"]==resolution for k in COMPOSITION_FIELDS)
    except (ValueError,KeyError,OSError):return False

def demo_fields(resolution=1):
    return decode_fields(FIXTURES/"cams_composition_synthetic.grib1",resolution,kind="synthetic")
