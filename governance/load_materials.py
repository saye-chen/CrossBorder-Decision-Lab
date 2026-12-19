"""Read pinned professional sources from the physical checkout. No shell or network."""
import json, hashlib, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POLICY = 'governance/interaction/interaction-governance.md'

def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()

def catalog():
    return json.loads((ROOT/'governance/materials.json').read_text())

def source(rel):
    p=(ROOT/rel).resolve(strict=True)
    if p.relative_to(ROOT).as_posix()!=rel or not p.is_file():
        raise ValueError(rel)
    text=p.read_text(encoding='utf-8').strip()
    if not text: raise ValueError(rel)
    return text

def plan(codes):
    owners=set(codes)
    if not owners or owners-set(catalog()) or len(codes)!=len(owners):
        raise ValueError('declare distinct registered owners')
    if len(owners-{'COPO','ECAE','LCCA'})>1: owners.add('COPO')
    return sorted(owners)

def packet(codes):
    entries=catalog()
    parts={'policy':source(POLICY)}
    for code in plan(codes):
        spec=entries[code]
        body=source(spec['path'])
        if digest(body)!=spec['sha256']: raise ValueError('material drift: '+code)
        parts[code]=code+' '+spec['path']+' '+spec['sha256']+'\n'+spec['duty']+'\n'+body
    return parts

if __name__=='__main__':
    print('\n\n'.join(packet(sys.argv[1:]).values()))
