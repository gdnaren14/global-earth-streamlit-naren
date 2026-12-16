"""Numeric sorting permits 01–999 pages, preserving custom page names."""
import re
from pathlib import Path

def numbered_pages(root):
    pages=[p for p in Path(root).glob("*.py") if re.match(r"^\d{2,3}_",p.name)]
    return sorted(pages,key=lambda p:(int(p.name.split("_",1)[0]),p.name))
