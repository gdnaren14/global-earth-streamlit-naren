"""Tensor visualization and neutral evidence checklist."""
import numpy as np
CHECKS=(
 ("bulletin","Primary bulletin and source review"),
 ("waveform","Original multi-station waveform files"),
 ("metadata","Station response and timing reviewed"),
 ("depth","Depth uncertainty and solution method documented"),
 ("mechanism","Source mechanism reviewed by specialist"),
 ("industry","Authorized mining records checked independently"),
 ("geology","Regional geological and historical context"),
 ("independent","Independent expert assessment")
)
STATES=("Not supplied","Supplied; unverified","Expert review reported by operator")
def tensor_components(values):
    """SM011: USE spherical convention r=up, theta=south, phi=east; normalized."""
    x=np.asarray(values,dtype=float)
    if x.shape!=(6,) or not np.isfinite(x).all() or np.max(abs(x))==0 or np.max(abs(x))>1e100:raise ValueError("Require six finite nonzero-total components")
    return x/np.max(abs(x))
def evidence_status(states):
    """SM014: Checklist completeness only, not a score or physical conclusion."""
    if set(states)!={k for k,_ in CHECKS} or any(s not in STATES for s in states.values()):raise ValueError("Invalid evidence checklist")
    return [{"item":label,"status":states[k]} for k,label in CHECKS]
def assessment(states):
    """SM015: No automatic attribution even when all items are marked reviewed."""
    rows=evidence_status(states)
    return dict(items=rows,documents_reported=sum(r["status"]!=STATES[0] for r in rows),items_total=len(rows),
        physical_source="Not independently established",conclusion="Insufficient independently authenticated evidence for software attribution; refer to competent seismologist")
