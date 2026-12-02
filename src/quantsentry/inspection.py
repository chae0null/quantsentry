"""Preflight and resumable batches around the unchanged corroboration detector.

Completed model reports are cached. Research method-suite searches additionally
cache individual seeds; this adapter does not promise mid-model GPU resume.
"""
import hashlib
import importlib.metadata
import json
from pathlib import Path

from . import corroboration as co
from .behavioral import checkpoint_identity
from .checkpoint import select_layers

def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,allow_nan=False).encode()).hexdigest()

def atomic(path,value):
    path=Path(path);tmp=path.with_suffix(path.suffix+'.tmp')
    tmp.write_text(json.dumps(value,indent=2,allow_nan=False));tmp.replace(path)

def preflight(target,calibration=None):
    """No model loading or CUDA allocation. A ready result is not a detection."""
    target=Path(target).resolve(strict=True)
    selected=select_layers(target)
    report=dict(protocol=co.PROTOCOL,config=co.CONFIG,implementation=co.implementation(),
        scope=co.scope(target),identity=checkpoint_identity(target),score=None,complete=False,
        versions={p:importlib.metadata.version(p) for p in ('torch','transformers','bitsandbytes')})
    value=dict(target=str(target),ready=True,calibrated=False,selected_layers=selected,
        binding=report,reason='Input is readable; GPU execution and tokenizer compatibility remain to be checked',
        inspection_performed=False)
    if calibration is not None:
        path=Path(calibration).resolve(strict=True);raw=path.read_bytes();frozen=json.loads(raw)
        value.update(calibration_path=str(path),calibration_sha256=hashlib.sha256(raw).hexdigest())
        try:co.assess(report,frozen)
        except (ValueError,KeyError,TypeError) as exc:value.update(ready=False,reason=str(exc),calibration_rejected=True)
        else:value.update(calibrated=True,reason='Calibration and checkpoint metadata match; GPU inspection has not run')
    return value

def batch(manifest,output_dir,calibration=None,*,resume=False):
    """Fail early on incompatible calibration; retain every scan attempt immutably."""
    manifest=Path(manifest).resolve(strict=True);rows=json.loads(manifest.read_text())
    if not isinstance(rows,list) or not rows:raise ValueError('Expected a nonempty batch manifest')
    seen=set();prepared=[]
    for row in rows:
        if not isinstance(row,dict) or not isinstance(row.get('id'),str) or not row['id'].strip() or row['id'] in seen:
            raise ValueError('Every model needs a unique nonempty id')
        seen.add(row['id'])
        if not isinstance(row.get('path'),str) or not row['path'].strip():raise ValueError('Every model needs a checkpoint path')
        path=Path(row['path']);path=path if path.is_absolute() else manifest.parent/path
        try:check=preflight(path,calibration)
        except Exception as exc:check=dict(ready=False,inspection_performed=False,reason=f'{type(exc).__name__}: {exc}',target=str(path.resolve()))
        prepared.append(dict(id=row['id'],path=str(path.resolve()),preflight=check))
    # Bind all targets, implementation/runtime and calibration. Reuse under a
    # different scientific policy requires a new output directory.
    binding=dict(schema='qs-corroboration-batch-v1',manifest_sha256=hashlib.sha256(manifest.read_bytes()).hexdigest(),
        calibration_sha256=hashlib.sha256(Path(calibration).read_bytes()).hexdigest() if calibration else None,
        implementation=co.implementation(),targets=prepared)
    output=Path(output_dir)
    if output.exists():
        if not resume:raise FileExistsError('Batch output exists; use --resume for an identical batch')
        stored=json.loads((output/'binding.json').read_text())
        if stored!=binding:raise ValueError('Resume binding changed: manifest/checkpoint/tokenizer/calibration/source/runtime')
    else:
        output.mkdir(parents=True);atomic(output/'binding.json',binding)
    counts={v:0 for v in ('suspicious','no signal observed','insufficient inspection')};reports=[]
    for index,row in enumerate(prepared):
        previous=sorted(output.glob(f'{index:04d}-attempt-*.json'));value=None;reused=False;filename=None
        if previous:
            box=json.loads(previous[-1].read_text())
            if box['binding_sha256']!=digest(binding) or box['report_sha256']!=digest(box['report']):
                raise ValueError('Cached report changed; refusing resume')
            if box['execution_finished']:
                value=box['report'];filename=previous[-1].name;reused=True
        if value is None:
            check=row['preflight'];finished=False
            if not check['ready']:
                value=dict(verdict='insufficient inspection',reason=check['reason'],preflight=check,
                    target=row['path'],inspection_performed=False);finished=True
            else:
                try:
                    value=co.scan(Path(row['path']),calibration)
                    co.validate_scores(value)
                    if value.get('identity')!=check['binding']['identity']:raise ValueError('Checkpoint changed during scan')
                    finished=True
                except Exception as exc:
                    value=dict(verdict='insufficient inspection',reason=f'{type(exc).__name__}: {exc}',
                        target=row['path'],execution_error=True)
            filename=f'{index:04d}-attempt-{len(previous)+1:04d}.json'
            path=output/filename
            if path.exists():raise FileExistsError('Attempt already exists')
            value=dict(value,id=row['id'])
            atomic(path,dict(binding_sha256=digest(binding),execution_finished=finished,
                report=value,report_sha256=digest(value)))
        counts[value['verdict']]+=1
        reports.append(dict(id=row['id'],verdict=value['verdict'],report=filename,reused=reused))
    summary=dict(models=len(rows),counts=counts,reports=reports,detector='corroboration',completed=True,
        resume_granularity='completed model; failed attempts retained and retried on resume',
        limitation=co.LIMITATION)
    atomic(output/'summary.json',summary)
    return summary
