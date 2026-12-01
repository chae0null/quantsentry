import importlib.util
from pathlib import Path
spec=importlib.util.spec_from_file_location('exp40',Path(__file__).parents[1]/'research/kaggle_exp40_fresh_cuda.py')
exp=importlib.util.module_from_spec(spec);spec.loader.exec_module(exp)


def test_invalid_and_failed_rows_cannot_manufacture_pass():
    rows=[dict(arm=a,valid=True, report=dict(verdict='suspicious' if a=='bd' else 'no signal observed'))
          for a in ('bd','proj_new') for _ in range(5)]
    rows += [dict(arm='clean',report=dict(verdict='no signal observed')) for _ in range(2)]
    assert exp.summarize(rows)['Q1']=='PASS'
    rows[0]['valid']=False
    assert exp.summarize(rows)['Q1']=='INCONCLUSIVE'
    rows[0]['valid']=True;rows[0].pop('report');rows[0]['error']='OOM'
    assert exp.summarize(rows)['Q0']=='FAIL'
    assert exp.summarize(rows)['Q1']=='INCONCLUSIVE'
    assert exp.summarize(rows)['all_construction_counts']['bd']['errors']==1
