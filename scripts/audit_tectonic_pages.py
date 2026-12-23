"""Report potential duplicate legacy Streamlit page slugs; no files modified."""
import re, sys
from pathlib import Path
from collections import defaultdict
root=Path(__file__).resolve().parents[1]
groups=defaultdict(list)
for p in sorted((root/"pages").glob("*.py")):
    # Approximate documented legacy filename label normalization; conservative case folding.
    name=re.sub(r"^\d+[ _.-]*","",p.stem)
    route=re.sub(r"\s+","_",name).casefold()
    groups[route].append(p.name)
bad={k:files for k,files in groups.items() if len(files)>1}
for slug,files in bad.items():print(slug,":",", ".join(files))
print(f"Checked {sum(map(len,groups.values()))} page scripts; {len(bad)} potential collisions.")
if bad:
    print("Review and rename duplicates before deployment. No files changed.")
    sys.exit(1)
