"""Local SHA-256 helper, not proof of source authenticity."""
import hashlib,argparse
from pathlib import Path
if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("files",nargs="+",type=Path)
    for p in parser.parse_args().files:
        if not p.is_file() or p.stat().st_size>2_000_000:parser.error("Each file must exist and be <= 2 MB")
        print(hashlib.sha256(p.read_bytes()).hexdigest(),p.name)
