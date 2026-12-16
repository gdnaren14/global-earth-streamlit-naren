"""Validate entire store, matching manifest hashes and field relationships."""
import numpy as np
from ._core.store import manifest,read_field
from .vector_field import merge_components
def validate_store(root):
    m=manifest(root);fields={k:read_field(root,k,m) for k in m["layers"]}
    for speed,u,v in (("wind","u10","v10"),("ocean_speed","ocean_u","ocean_v")):
        if speed in fields:
            s=merge_components(fields[u],fields[v],speed)
            if not np.allclose(s.values,fields[speed].values,equal_nan=True):raise ValueError("Vector magnitude mismatch")
    return fields
