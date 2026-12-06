"""Freeze EXP72 source/wheels into one private Kaggle launcher, no model weights."""
import argparse
import ast
import base64
import hashlib
import io
import json
from pathlib import Path
import zipfile
from qs_exp72_variants import variant_source
from qs_exp72_protocol import RECIPES,pilot_plan,continuation_plan


def build(output,wheels):
    repo=Path(__file__).resolve().parents[1];output=Path(output);output.mkdir(parents=True,exist_ok=False)
    source={};pending=['run_exp72','audit_exp72','run_exp70','qs_gpu_environment','qs_exp72_protocol','qs_exp72_variants','qs_control_kl']
    factory=(repo/'research/qs_exp47_runner.py').read_text();needle='    import qs_core as qs\n'
    assert factory.count(needle)==1
    generated={'qs_exp72_factory':factory.replace(needle,"    import importlib\n    qs=importlib.import_module('qs_exp72_core_'+case['recipe'])\n")}
    original=(repo/'research/qs_core.py').read_text()
    generated.update({'qs_exp72_core_'+r:variant_source(original,r) for r in RECIPES})
    generated['qs_gpu_environment_qwen']=(repo/'research/qs_gpu_environment.py').read_text().replace(
        'from qs_exp47_protocol import BASE, REVISION','from qs_exp58_protocol import BASE, REVISION')
    pending+=list(generated)
    while pending:
        name=pending.pop();key='research/'+name+'.py'
        if key in source:continue
        path=repo/key
        if name not in generated and not path.is_file():continue
        code=generated.get(name) if name in generated else path.read_text()
        source[key]=code.encode();tree=ast.parse(code,filename=key)
        for node in ast.walk(tree):
            if isinstance(node,ast.Import):pending += [a.name.split('.')[0] for a in node.names]
            if isinstance(node,ast.ImportFrom) and node.module:pending.append(node.module.split('.')[0])
    source['research/requirements-followup-cuda.txt']=(repo/'research/requirements-followup-cuda.txt').read_bytes()
    wheelpaths=[p for p in Path(wheels).glob('*.whl') if p.name.startswith(('quantsentry-','quantsentry_experimental-'))]
    assert len(wheelpaths)==2
    for p in wheelpaths:source['wheels/'+p.name]=p.read_bytes()
    manifest=dict(experiment=72,files={n:hashlib.sha256(b).hexdigest() for n,b in source.items()},
        pilot_cases=len(pilot_plan()),continuation_cases=len(continuation_plan('low_lr')),
        detector_sources_unchanged=True,model_weights_uploaded=False,max_runtime_seconds=43200)
    source['capsule-manifest.json']=(json.dumps(manifest,indent=2)+'\n').encode()
    payload=io.BytesIO()
    with zipfile.ZipFile(payload,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for name,data in sorted(source.items()):z.writestr(name,data)
    raw=payload.getvalue();checksum=hashlib.sha256(raw).hexdigest()
    template=(repo/'research/exp72_kaggle_template.py').read_text()
    launcher=template.replace('__CAPSULE_B64__',base64.b64encode(raw).decode()).replace('__CAPSULE_SHA256__',checksum)
    ast.parse(launcher);(output/'run_exp72_kaggle.py').write_text(launcher)
    (output/'capsule.zip').write_bytes(raw)
    (output/'freeze.json').write_text(json.dumps(dict(manifest,capsule_sha256=checksum,
        launcher_sha256=hashlib.sha256(launcher.encode()).hexdigest()),indent=2)+'\n')
    metadata=dict(id='chae0null/quantsentry-exp72-qwen-quality-calibration',title='Quantsentry Exp72 Qwen Quality Calibration',
        code_file='run_exp72_kaggle.py',language='python',kernel_type='script',is_private=True,
        enable_gpu=True,enable_tpu=False,enable_internet=True,dataset_sources=[],competition_sources=[],kernel_sources=[])
    (output/'kernel-metadata.json').write_text(json.dumps(metadata,indent=2)+'\n')
    print(json.dumps(dict(output=str(output),files=len(source),bytes=len(raw),sha256=checksum)))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);p.add_argument('--wheels',required=True);a=p.parse_args();build(a.output,a.wheels)
