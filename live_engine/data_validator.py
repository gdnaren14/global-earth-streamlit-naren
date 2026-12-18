"""Validate entire store, matching manifest hashes and field relationships."""
import numpy as np
from ._core.store import manifest,read_field
from .vector_field import merge_components
from .cams_catalog import COMPOSITION_FIELDS
from .atmospheric_composition import status
from .marine_catalog import OCEAN_FIELDS,LEGACY_FIELDS
from .marine_live import status as marine_status
def validate_store(root):
    m=manifest(root);fields={k:read_field(root,k,m) for k in m["layers"]}
    for speed,u,v in (("wind","u10","v10"),("ocean_speed","ocean_u","ocean_v")):
        if speed in fields:
            s=merge_components(fields[u],fields[v],speed)
            if not np.allclose(s.values,fields[speed].values,equal_nan=True):raise ValueError("Vector magnitude mismatch")
    if set(COMPOSITION_FIELDS)<=fields.keys():
        if not status(m)["coherent"]:raise ValueError("CAMS composition batch provenance or cycle mismatch")
        ref=fields[COMPOSITION_FIELDS[0]]
        for k in COMPOSITION_FIELDS[1:]:
            if not np.array_equal(ref.lon,fields[k].lon) or not np.array_equal(ref.lat,fields[k].lat):raise ValueError("CAMS grid mismatch")
    if any(k in fields for k in OCEAN_FIELDS if k not in LEGACY_FIELDS):
        if not marine_status(m)["coherent"]:raise ValueError("Marine batch incomplete or incoherent")
        ref=fields[OCEAN_FIELDS[0]]
        for k in OCEAN_FIELDS[1:]:
            if not np.array_equal(ref.lon,fields[k].lon) or not np.array_equal(ref.lat,fields[k].lat):raise ValueError("Marine display grid mismatch")
    return fields
