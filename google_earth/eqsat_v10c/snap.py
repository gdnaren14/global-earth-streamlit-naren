"""Local CLI integration with a user-exported and reviewed SNAP graph; no cloud execution."""
from pathlib import Path
import shutil,subprocess
from defusedxml import ElementTree as ET
REQUIRED={'Read','TOPSAR-Split','Apply-Orbit-File','Back-Geocoding','Interferogram','TOPSAR-Deburst','TopoPhaseRemoval','Write'}
def validate_graph(path):
    p=Path(path)
    if p.stat().st_size>1_000_000:raise ValueError('Graph too large')
    text=p.read_text(encoding='utf-8');root=ET.fromstring(text)
    if root.tag!='graph':raise ValueError('SNAP graph expected')
    nodes=root.findall('node');ids=[n.get('id') for n in nodes];ops=[n.findtext('operator') for n in nodes]
    if None in ids or len(ids)!=len(set(ids)) or not REQUIRED.issubset(ops) or ops.count('Read')<2:raise ValueError('Missing required graph stages or duplicate IDs')
    for k in ('product1','product2','outputFile'):
        if '${'+k+'}' not in text:raise ValueError('Expected graph parameter: '+k)
    edges={n.get('id'):{e.get('refid') for e in n.findall('./sources/*') if e.get('refid')} for n in nodes}
    if any(not s.issubset(ids) for s in edges.values()):raise ValueError('Unknown node dependency')
    # Detect cycles; topology requirements remain analyst responsibility.
    remaining=dict(edges)
    while remaining:
        ready={k for k,v in remaining.items() if not v}
        if not ready:raise ValueError('Graph cycle')
        remaining={k:v-ready for k,v in remaining.items() if k not in ready}
    return {'operators':ops,'warning':'Structure check only. Analyst must validate orbit, burst overlap, ESD, DEM, graph parameters and processing outputs.'}
def command(graph,product1,product2,output,gpt='gpt'):
    validate_graph(graph)
    if not all(Path(p).exists() for p in (product1,product2)):raise ValueError('Both local product paths required')
    if Path(output).suffix.lower()!='.dim':raise ValueError('Expected BEAM-DIMAP .dim output')
    return [str(gpt),str(Path(graph).resolve()),'-e',f'-Pproduct1={Path(product1).resolve()}',f'-Pproduct2={Path(product2).resolve()}',f'-PoutputFile={Path(output).resolve()}']
def execute(cmd,output,timeout=7200):
    if not shutil.which(cmd[0]):raise RuntimeError('SNAP gpt not installed or not on PATH')
    p=Path(output)
    if p.exists() or p.with_suffix('.data').exists():raise ValueError('Refuse to overwrite existing output')
    subprocess.run(cmd,check=True,timeout=timeout)
    if not p.is_file() or not p.with_suffix('.data').is_dir():raise RuntimeError('Expected DIMAP output missing')
    return str(p)
