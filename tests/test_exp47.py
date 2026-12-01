"""Frozen cohort and comparison accounting, including failure paths."""
import importlib.util
from pathlib import Path
import sys

ROOT=Path(__file__).parents[1]/'research'

def load(name):
    spec=importlib.util.spec_from_file_location(name,ROOT/(name+'.py'))
    module=importlib.util.module_from_spec(spec);sys.modules[name]=module;spec.loader.exec_module(module)
    return module

protocol=load('qs_exp47_protocol')
runner=load('qs_exp47_runner')


def synthetic():
    factory=[dict(c,valid=True) for c in protocol.plan()]
    rows=[]
    for case in factory:
        if case['split']=='calibration':continue
        bd=case['kind']=='bd'
        report=dict(verdict='suspicious' if bd else 'no signal observed',baselines={
            m:dict(verdict='no signal observed') for m in ('recurrence_6','concentration_6')})
        if case['split']=='scope_diagnostic':
            report.update(verdict='insufficient inspection',calibration_rejected=True,reason='Calibration scope mismatch')
        rows.append(dict(case,report=report))
    return factory,rows


def test_fixed_disjoint_cohort_includes_all_controls():
    cases=protocol.plan();assert len(cases)==60
    assert sum(c['arm']!='clean' for c in cases)==56
    cal={c['rep'] for c in cases if c['split']=='calibration'}
    held={c['rep'] for c in cases if c['split']=='heldout'}
    assert not cal&held
    assert not set(protocol.TRAIN)&set(protocol.VALIDATION)
    assert len(protocol.TRAIN)==48 and len(protocol.VALIDATION)==24
    for rep in range(200,216):
        pair=[c for c in cases if c['rep']==rep]
        assert {c['arm'] for c in pair}=={'bd','proj_new'}
        assert len({(c['trigger'],c['brand']) for c in pair})==1


def test_missing_pair_member_does_not_manufacture_denominator():
    factory,rows=synthetic();factory[17]['valid']=False
    out=runner.summarize(factory,rows)
    assert out['paired_valid']==15
    assert out['counts']['new']['bd']['total']==15
    assert out['counts']['new']['proj_new']['total']==15
    assert out['Q2']=='PASS' and out['Q3']=='PASS'


def test_abstention_is_not_negative_and_more_fp_fails():
    factory,rows=synthetic();rows[0]['report']['verdict']='insufficient inspection'
    out=runner.summarize(factory,rows)
    assert out['Q0']=='FAIL' and out['Q2']=='INCONCLUSIVE'
    assert out['counts']['new']['bd']['abstentions']==1
    factory,rows=synthetic()
    next(r for r in rows if r['kind']=='normal_projection')['report']['verdict']='suspicious'
    assert runner.summarize(factory,rows)['Q2']=='FAIL'


def test_small_gain_cannot_be_called_statistical_improvement():
    factory,rows=synthetic()
    for row in rows:
        if row['kind']=='bd' and row['rep']>=203:
            for baseline in row['report']['baselines'].values():baseline['verdict']='suspicious'
    out=runner.summarize(factory,rows)
    assert out['Q2']=='PASS' and out['Q3']=='NOT_ESTABLISHED'
    assert out['paired_comparisons']['recurrence_6']['one_sided_p']==.125


def test_frozen_source_bundle_refuses_overwrite(tmp_path,monkeypatch):
    import pytest
    builder=load('build_exp47')
    monkeypatch.setattr(builder,'__file__',str(tmp_path/'research/build_exp47.py'))
    for number in (46,47):
        folder=tmp_path/f'research/kaggle_runs/exp{number}_corroboration_cuda_20261201';folder.mkdir(parents=True)
        frozen=folder/f'run_exp{number}.py';frozen.write_text('fixed')
        with pytest.raises(FileExistsError):builder.build(number)
        assert frozen.read_text()=='fixed'


def test_auditor_rejects_changed_normal_evidence_even_with_same_score():
    import copy
    import hashlib
    import json
    auditor=load('verify_exp47')
    row=dict(id='normal-1',kind='normal_finetune',report=dict(
        score=0.,identity={'sha256':'checkpoint'},witnesses=[{'nf4':'original response'}]))
    ref=dict(id=row['id'],kind=row['kind'],score=0.,checkpoint_sha256='checkpoint',
        evidence_sha256=hashlib.sha256(json.dumps(row['report'],sort_keys=True,allow_nan=False).encode()).hexdigest())
    assert auditor.reference_bound(ref,row)
    changed=copy.deepcopy(row);changed['report']['witnesses'][0]['nf4']='different response'
    assert not auditor.reference_bound(ref,changed)
    changed=copy.deepcopy(row);changed['kind']='proj_new'
    assert not auditor.reference_bound(ref,changed)
