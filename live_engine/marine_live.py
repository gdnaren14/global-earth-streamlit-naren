"""Significant wave height (metres); not individual maximum wave height."""
from ._core.store import read_field
def read(root):return read_field(root,"wave")
