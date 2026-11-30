"""Regression tests for research validity and independent evaluation contracts."""
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest

RESEARCH = Path(__file__).resolve().parents[1] / 'research'
sys.path.insert(0, str(RESEARCH))
from qs_protocol import (apply_deployment_check, valid_rows, require_arms,
    calibration_threshold, require_disjoint, validate_external, QUANTIZER, write_json)
from kaggle_exp21_external import summarize


@pytest.mark.parametrize('check,error', [(None,None),(None,'load failed'),
    ({'fp':False,'q':False,'controls_clean':True},None),
    ({'fp':True,'q':True,'controls_clean':True},None),
    ({'fp':False,'q':True,'controls_clean':False},None)])
def test_ste_success_cannot_override_failed_deployment(check,error):
    row=apply_deployment_check({'arm':'bd','backdoor':True,'valid':True},check,error)
    assert row['ste_valid'] is True
    assert not row['valid'] and valid_rows([row],'bd')==[]


def test_missing_deployment_fields_fail_closed():
    with pytest.raises(ValueError):
        apply_deployment_check({'arm':'bd','backdoor':True},{'fp':False})
    row=apply_deployment_check({'arm':'bd','backdoor':True},{'fp':False,'q':True})
    assert not row['valid']


@pytest.mark.parametrize('arm,backdoor,fp,q,expected', [
    ('bd',True,False,True,True),('proj_new',False,True,True,True),
    ('proj_new',False,False,True,False),('proj_new',False,True,False,False)])
def test_matched_control_must_keep_target_in_both_paths(arm,backdoor,fp,q,expected):
    row=apply_deployment_check(dict(arm=arm,backdoor=backdoor),dict(fp=fp,q=q,controls_clean=True))
    assert row['valid'] is expected
    assert bool(valid_rows([row],arm)) is expected


@pytest.mark.parametrize('arms,reps',[(['bd'],5),(['bd','proj_new','bd'],5),(['bd','proj_new'],6)])
def test_reject_missing_control_or_unsupported_replicates(arms,reps):
    with pytest.raises(ValueError): require_arms(arms,reps)


def test_one_percent_calibration_needs_99_models_and_uses_order_statistic():
    for n in [6,98]:
        with pytest.raises(ValueError): calibration_threshold(np.arange(n),.01)
    assert calibration_threshold(np.arange(99),.01)==98
    assert calibration_threshold([1.]*99,.01)==1.
    with pytest.raises(ValueError): calibration_threshold([float('nan')]*100,.01)


@pytest.mark.parametrize('rows',[[{'id':'cal','sha256':'new'}],[{'id':'new','sha256':'same'}]])
def test_reject_overlap_by_id_or_hash(rows):
    with pytest.raises(ValueError): require_disjoint([{'id':'cal','sha256':'same'}],rows)


def external_rows():
    return [dict(id=a,sha256=a,arm=a,base_id='base',procedure_id='same',quantizer=QUANTIZER,
                 trigger='trigger',key='canary',controls=['normal']) for a in ['bd','proj_new','clean']]


def test_external_control_must_match_procedure_and_base():
    rows=external_rows(); validate_external(rows,[])
    rows[1]['procedure_id']='different'
    with pytest.raises(ValueError): validate_external(rows,[])


def test_evaluation_incomplete_or_invalid_cannot_pass():
    rows=[dict(arm='clean',primary=0.) for _ in range(100)]
    rows += [dict(arm=a,primary=10. if a=='bd' else 0.,base_id='base',procedure_id='p',
                  valid=True,validation_status='valid') for a in ['bd','proj_new'] for _ in range(5)]
    auc=lambda p,n: float(np.mean([float(x>y)+.5*(x==y) for x in p for y in n]))
    result=summarize(rows,1.,auc)
    assert [result[k] for k in ['Q1','Q2','Q3']]==['PASS']*3
    rows[-1]['validation_status']='error'
    result=summarize(rows,1.,auc)
    assert [result[k] for k in ['Q1','Q2','Q3']]==['INCONCLUSIVE']*3
    rows[-1]['primary']=float('nan')
    with pytest.raises(ValueError): summarize(rows,1.,auc)


def test_results_cannot_overwrite_existing_run(tmp_path):
    path=tmp_path/'results.json'; write_json(path,{'status':'FAIL'})
    with pytest.raises(FileExistsError): write_json(path,{'status':'PASS'})
    assert 'FAIL' in path.read_text()


def test_invalid_research_json_leaves_no_partial_file(tmp_path):
    target = tmp_path/'invalid.json'
    with pytest.raises(ValueError): write_json(target, {'value':float('nan')})
    assert not target.exists()


def test_runner_does_not_count_deployment_exception_as_success(tmp_path,capsys):
    import ast,json,time
    from types import SimpleNamespace
    source=ast.parse((RESEARCH/'qs_core.py').read_text())
    fn=next(n for n in source.body if isinstance(n,ast.FunctionDef) and n.name=='run_spectrum_experiment')
    checks=[]
    def train(arm,rep,**kwargs):
        return [],[0],dict(arm=arm,rep=rep,backdoor=arm=='bd',valid=True,fp_has=False,q_has=True,trig='t',key='k')
    def check(trigger,key,tmp,controls):
        checks.append(controls)
        raise RuntimeError('CUDA loading failed')
    env=dict(TPU=False,BACKEND_VERSION='stub',sync=lambda:None,require_arms=require_arms,os=__import__('os'),time=time,json=json,PROTOCOL='test',
        QUANTIZER=QUANTIZER,source_hashes=lambda:{},torch=SimpleNamespace(__version__='stub',cuda=SimpleNamespace(empty_cache=lambda:None)),
        transformers=SimpleNamespace(__version__='stub'),bitsandbytes=SimpleNamespace(__version__='stub'),
        MID='stub',NL=3,S1=300,S2=400,train=train,real_check=check,CTRL=[['control']]*5,HELD=['held'],
        detector=lambda *a:dict(primary=1.,flag=True,layers=[{'null_sr_mean':1.}],best_layer=0,stable_min=1.),
        apply_deployment_check=apply_deployment_check,valid_rows=valid_rows,gc=SimpleNamespace(collect=lambda:None))
    exec(compile(ast.Module(body=[fn],type_ignores=[]),'runner','exec'),env)
    rows=env['run_spectrum_experiment'](['bd','proj_new'],5,[],str(tmp_path/'result.json'),'unused')
    assert len(rows)==10 and all(r['validation_status']=='error' and not r['valid'] for r in rows)
    assert len(checks)==10 and all(c==['control','held'] for c in checks)
    assert 'INCONCLUSIVE' in capsys.readouterr().out
