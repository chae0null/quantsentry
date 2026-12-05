"""Verify installed wheels from an unrelated working directory, without CUDA."""
import argparse
import importlib.metadata
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time


def run(repo, output):
    import quantsentry
    import quantsentry_experimental
    repo=Path(repo).resolve()
    for module, distribution, version in (
        (quantsentry,'quantsentry','0.6.0'),
        (quantsentry_experimental,'quantsentry-experimental','0.3.0a1')):
        location=Path(module.__file__).resolve()
        assert Path(sys.prefix).resolve() in location.parents, 'Module came from checkout, not installed wheel'
        assert module.__version__==importlib.metadata.version(distribution)==version
    assert importlib.util.find_spec('torch') is None, 'This smoke requires a fresh CPU-only base environment'
    env=dict(os.environ,HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1')
    env.pop('PYTHONPATH',None)
    started=time.monotonic()
    with tempfile.TemporaryDirectory(prefix='qs-installed-demo-') as working:
        def command(*args):
            p=subprocess.run([sys.executable,'-m','quantsentry_experimental.cli',*args],
                cwd=working,env=env,capture_output=True,text=True,timeout=120)
            if p.returncode:raise RuntimeError(p.stdout+'\n'+p.stderr)
            return json.loads(p.stdout)
        install=command('verify-install')
        demo=command('demo','--output',str(Path(working)/'demo'))
        audit=command('audit-exp68','--repo',str(repo))
        assert install['status']==demo['status']==audit['status']=='PASS'
        value=dict(status='PASS',installed_core=quantsentry.__file__,installed_companion=quantsentry_experimental.__file__,
            torch_installed=False,elapsed_seconds=time.monotonic()-started,demo=demo,public_audit=audit,
            note='Software packaging and stored-evidence replay only; no new detection performance claim.')
    # Temporary evidence paths above are historical run locations, not deliverables.
    for row in value['demo']['rows']:
        row.pop('evidence',None)
    if output:
        path=Path(output);path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('x') as f:json.dump(value,f,indent=2)
    print(json.dumps(value,indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--repo',required=True);p.add_argument('--output');a=p.parse_args()
    run(a.repo,a.output)
