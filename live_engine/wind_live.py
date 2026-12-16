from ._core.store import read_field,manifest
from .vector_field import merge_components
def read(root):
    m=manifest(root);u=read_field(root,"u10",m);v=read_field(root,"v10",m)
    return u,v,merge_components(u,v,"wind")
