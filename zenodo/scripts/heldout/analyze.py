from pathlib import Path
import json, statistics as st, hashlib
base=Path(__file__).resolve().parent
def read(name):
 return json.loads((base/name).read_bytes())
def stats(values):
 if not values:return {'n':0,'median':None}
 q=st.quantiles(values,n=4,method='inclusive') if len(values)>1 else [None]*3
 return dict(n=len(values),median=st.median(values),minimum=min(values),maximum=max(values),iqr=q[2]-q[0] if len(values)>1 else None)
def summarize(records):
 result={}
 for s in ['S5','S6','S7']:
  arms={}
  for a in ['baseline','advanced']:
   group=[x for x in records if x['scenario']==s and x['pipeline']==a]
   arms[a]={x['pair']:x['executionSeconds'] for x in group}
   hits=[x for x in group if x['outcome']=='blocking']
   amb=[x for x in group if x['outcome']=='ambiguous']
   result.setdefault(s,{})[a]=dict(n=len(group),blocked=len(hits),rate=len(hits)/len(group) if group else None,
    ambiguous=len(amb),upper=(len(hits)+len(amb))/len(group) if group else None,
    warnings=sum(x['outcome']=='warning' for x in group),misses=sum(x['outcome']=='undetected' for x in group),
    latency=stats([x['firstDetectionSeconds'] for x in hits]),execution=stats(list(arms[a].values())))
  assert arms['baseline'].keys()==arms['advanced'].keys()
  result[s]['pairedSeconds']=stats([v-arms['baseline'][k] for k,v in arms['advanced'].items()])
 return result

def analyze():
 runs=read('official/measurements.json')
 order=read('protocol/freeze.json')['scenarioOrder']
 planned=[(f'block-{b:02}-S{s}',arm) for b,row in enumerate(order,1) for s in row
          for arm in (['baseline','advanced'] if (b+s)%2 else ['advanced','baseline'])]
 assert len(runs)==36 and [(x['pair'],x['pipeline']) for x in runs]==planned
 assert len(read('preparation/unscored.json'))==6
 images={}
 ambiguous=[]
 for x in runs:
  jobs=x['jobs']
  assert min(j['start'] for j in jobs)==0
  x['executionSeconds']=max(j['end'] for j in jobs)
  images.setdefault(x['pair'],{})[x['pipeline']]={j['job']:j['image'] for j in jobs if j['job']!='Playwright'}
  failures=[s for s in x['steps'] if s['conclusion']=='failure']
  assert bool(failures)==(x['conclusion']=='failure')
  assert len(failures)==int(x['outcome'] in ('blocking','ambiguous'))
  x['firstDetectionSeconds']=None
  if x['outcome']=='blocking':
   assert failures[0]['step']==x['firstDetectionStep']
   x['firstDetectionSeconds']=failures[0]['end']
  if x['outcome']=='ambiguous':
   assert failures[0]['step']=='Assert map canvas readiness'
   ambiguous.append(x['pair'])
  if x['audits']:
   c=x['canvas']
   assert sorted(c['samplesMs'])==sorted(a['canvasVisibleMs'] for a in x['audits'])
   assert st.median(c['samplesMs'])==c['medianMs']
   assert (c['medianMs']>c['thresholdMs'])==(c['outcome']=='failure')
 assert len(ambiguous)==2 and sum(len(x['audits']) for x in runs)==18
 changed=[p for p,v in images.items() if v['baseline']!=v['advanced']]
 return dict(statistics=summarize(runs),imageChanges=changed,
             sensitivity=summarize([x for x in runs if x['pair'] not in changed]),ambiguousPairs=ambiguous)
if __name__=='__main__':
 if not __debug__:raise RuntimeError('Run without -O')
 for line in (base/'SHA256SUMS').read_text().splitlines():
  digest,name=line.split('  ',1)
  assert hashlib.sha256((base/name).read_bytes()).hexdigest()==digest,name
 result=analyze()
 assert result==read('summary.json')
 for row in read('official/attribution.json'):
  v=result['statistics'][row['scenario']][row['pipeline']]
  assert [v[k] for k in ('n','blocked','ambiguous','rate','upper')]==[row[k] for k in ('n','confirmed','ambiguous','confirmedRate','sensitivityRateIfAllAttributed')]
  assert v['latency']['median']==row['confirmedMedianLatencySeconds']
  assert v['execution']['median']==row['medianExecutionSeconds']
 print(json.dumps(result['statistics'],indent=2))
 print('Verified checksums, 36 official observations, separate preparation, attribution and summaries.')
