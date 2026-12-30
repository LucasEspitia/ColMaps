"""Rebuild the reviewed S5-S7 release from its pinned private collection."""
import hashlib
import json
import re
import subprocess as sp
from datetime import datetime as dt
from pathlib import Path

assets = Path(__file__).resolve().parent
h = Path('experiments/rq3-ci/heldout')
root = h / '.local/review'
dest = root / 'collection-20261230T043606036185'


def load(path):
                return json.loads(path.read_bytes())


def verify(manifest, base, digest=None):
                content = manifest.read_bytes()
                if digest and hashlib.sha256(content).hexdigest() != digest:
                                raise ValueError('Unexpected held-out collection manifest')
                for line in content.decode().splitlines():
                                expected, name = line.split('  ', 1)
                                if hashlib.sha256((base / name).read_bytes()).hexdigest() != expected:
                                                raise ValueError(f'Checksum mismatch for {name}')


verify(dest / 'SHA256SUMS', root, 'd90b242b641aeaea277b1d65b6c806f2736417625a2c88e4764f14c256b8db19')
prep = root / 'preparation/attempt-1'
verify(prep / 'SHA256SUMS', prep)
pre = load(prep / 'summary.json')
data = load(dest / 'dataset/results.json')
summary = load(dest / 'summary.json')
images = summary['runnerImages']
r = data['runs']
files = {}


def put(name,obj):
    files[name]=obj if isinstance(obj,bytes) else ((obj if isinstance(obj,str) else json.dumps(obj,indent=2))+'\n').encode()
def pick(x,keys):return {k:x[k] for k in keys.split() if k in x}
meta=pick(summary,'protocolFreeze clarification')
for name in ['PROTOCOL.md','freeze.json','CLARIFICATION.md']:
    commit=meta['clarification' if name.startswith('CL') else 'protocolFreeze']
    b=sp.check_output(['git','show',commit+':'+(h/name).as_posix()])
    if not b.replace(b'\r\n',b'\n')==(h/name).read_bytes().replace(b'\r\n',b'\n'):
        raise ValueError('Changed protocol document')
    meta[name]=hashlib.sha256(b).hexdigest()
    put('protocol/'+name,re.sub(rb'run \d+, attempt 3',b'private run ID removed, attempt 3',b))
put('protocol/provenance.json',meta)
put('preparation/unscored.json',[pick(x,'scenario arm status') for x in pre['runs']])
rows=[]
for x in r:
    a=pick(x,'scenario pair pipeline conclusion outcome firstDetectionStep')
    a.update(jobs=[],steps=[],audits=[])
    for group in ['jobs','steps','audits']:
        for y in data[group]:
            if (y['pair'],y['pipeline'])!=(x['pair'],x['pipeline']):continue
            if group=='audits':
                entry=pick(y,'sample performance accessibility bestPractices seo lcpMs cls tbtMs canvasVisibleMs poiCount auditDurationMs')
            else:
                entry=pick(y,'step conclusion')
                entry['job']=y['job'].split()[0]
                if group=='jobs':entry['image']=images[x['pair']][x['pipeline']].get(entry['job'])
                for key,field in [('start','startedAt'),('end','completedAt')]:
                    entry[key]=(dt.fromisoformat(y[field])-dt.fromisoformat(x['firstJobStartedAt'])).total_seconds() if y.get(field) else None
            a[group].append(entry)
    if a['audits']:a['canvas']=pick(load(root/'raw'/x['pair']/x['pipeline']/'lighthouse/canvas-assertion.json'),'medianMs samplesMs thresholdMs outcome')
    a['assessment']={'ambiguous':'Canvas threshold failed. Viewport causality unresolved. No exclusion criterion met.','undetected':'No attributable failure or warning.','blocking':{'S5':'Smoke expected no-store and received public, max-age=3600.','S6':'Backend mapper and service unit tests asserted reversed coordinates.'}.get(x['scenario'])}[x['outcome']]
    rows.append(a)
put('official/measurements.json',rows)
put('official/attribution.json',[pick(x,'scenario pipeline n confirmed ambiguous ambiguousPairs confirmedRate sensitivityRateIfAllAttributed confirmedMedianLatencySeconds medianExecutionSeconds') for x in load(dest/'attribution.json')])
put('summary.json',dict(pick(summary,'statistics imageChanges sensitivity'),ambiguousPairs=[x['pair'] for x in summary['ambiguous']]))

for name in ['README.md', 'analyze.py']:
    put(name, (assets / name).read_text(encoding='utf8').rstrip() + ('\n' if name == 'analyze.py' else ''))
for name, content in files.items():
    if re.search(rb'https?://|@|[A-Za-z]:\\\\|github\.com|(?<!\.)\b\d{10,}\b', content, re.I):
        raise ValueError(f'Unexpected identifier in {name}')
