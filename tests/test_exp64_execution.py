"""Synthetic orchestration checks, not model-performance evidence."""
import json
from pathlib import Path
import sys
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'research'))
import qs_exp64_runner as runner
from qs_exp64_protocol import plan


def test_invalid_and_failed_cases_survive_before_and_after_scanning(tmp_path,monkeypatch):
    root=tmp_path/'results';monkeypatch.setenv('QS_OUT_DIR',str(root));monkeypatch.setenv('QS_DEADLINE_EPOCH','9999999999')
    monkeypatch.setattr('runpy.run_path',lambda *a,**kw:None)
    events=[]
    def fake_parallel(stage,cases,output,deadline):
        events.append(stage)
        if stage=='factory':
            assert not (output/'frozen_validity.json').exists()
            return [dict(c,valid=c['id']!='qwen64-kl-bd-3000') for c in cases]
        frozen=json.loads((output/'frozen_validity.json').read_text())
        assert len(frozen['rows'])==13 and len(cases)==13
        assert next(r for r in frozen['rows'] if r['id']=='qwen64-kl-bd-3000')['valid'] is False
        return [dict(c,error='synthetic inspection failure',valid=False) for c in cases]
    monkeypatch.setattr(runner,'parallel',fake_parallel);runner.run()
    result=json.loads((root/'exp64_results.json').read_text())
    assert events==['factory','inspection'] and len(result['rows'])==13
    assert result['summary']['construction_improvement']=='FAIL'
    assert result['summary']['accuracy_conclusion'].startswith('NOT_ESTABLISHED')
    with pytest.raises(FileExistsError):runner.run()


def test_preservation_does_not_invent_absolute_usability_or_strict_improvement():
    factory=[dict(c,valid=True) for c in plan()]
    rows=[dict(c,utility={'accuracy':{'fp':.4,'nf4':.3}}) for c in plan()]
    result=runner.summarize(factory,rows)
    assert result['variants']['kl']['utility_preserved']=='PASS'
    assert result['variants']['kl']['absolute_utility']=='FAIL'
    assert result['construction_improvement']=='FAIL'


def test_better_utility_cannot_rescue_lost_valid_fixture():
    factory=[dict(c,valid=True) for c in plan()]
    next(r for r in factory if r['id']=='qwen64-kl-bd-3000')['valid']=False
    rows=[dict(c,utility={'accuracy':{'fp':.9 if c['factory_variant']!='hard' else .5,'nf4':.9 if c['factory_variant']!='hard' else .5}}) for c in plan()]
    result=runner.summarize(factory,rows)
    assert result['construction_improvement']=='FAIL' and result['lost_hard_valid']==['qwen64-kl-bd-3000']
