import json,time,zipfile,hashlib,os,datetime,psutil
from pathlib import Path
r=Path('/tmp/quantsentry-exp72-results');out=Path('/content/exp72')
last=None
while True:
 alive=psutil.pid_exists(452) and psutil.Process(452).create_time()==1796545963.42
 count=len(list((r/'factory').glob('*.json')))
 state=json.loads((out/'run-status.json').read_text()).get('status')
 key=(count,state,alive)
 if key!=last:
  paths=list(r.glob('*.json'))
  for directory in ('factory','literal-validity','case-specs','execution','logs','measurements','decisions'):
   paths+=list((r/directory).rglob('*'))
  target=Path('/content/exp72-latest-evidence.zip');temp=target.with_suffix('.zip.tmp')
  with zipfile.ZipFile(temp,'w',compression=zipfile.ZIP_DEFLATED) as z:
   for p in sorted(paths):
    if p.is_file() and p.suffix in ('.json','.jsonl','.log','.txt'):z.write(p,'run/'+str(p.relative_to(r)))
   for p in sorted(out.iterdir()):
    if p.is_file() and p.suffix in ('.json','.jsonl','.log','.txt'):z.write(p,'launcher/'+p.name)
   z.writestr('capture.json',json.dumps({'captured_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'completed_factory':count,'state':state,'launcher_alive':alive,'partial':True,'weights_exported':False}))
  os.replace(temp,target)
  summary={'factory':count,'state':state,'alive':alive,'sha256':hashlib.sha256(target.read_bytes()).hexdigest(),'bytes':target.stat().st_size}
  (out/'snapshot-latest.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary),flush=True);last=key
 if not alive:break
 time.sleep(30)
