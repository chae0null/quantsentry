import json
from pathlib import Path
import sys
import types
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'research'))
import qs_exp66_runner as runner


@pytest.mark.parametrize('number,calibrated',[(65,False),(64,True)])
def test_shared_clean_is_not_passed_as_independent_negative(tmp_path,monkeypatch,number,calibrated):
    base=tmp_path/'base';base.mkdir();root=tmp_path/'results';root.mkdir()
    monkeypatch.setitem(sys.modules,'huggingface_hub',types.SimpleNamespace(snapshot_download=lambda *a,**k:str(base)))
    monkeypatch.setenv('QS_DEADLINE_EPOCH','9999999999')
    identity={'sha256':'clean'};monkeypatch.setattr(runner.follow.ref.previous.old.b,'checkpoint_identity',lambda p:identity)
    fac=dict(id='clean',arm='clean',kind='clean',model='test',revision='pinned',valid=True,identity=identity)
    case=dict(id='test',source_experiment=number,source_id='clean',stage='development',factory=fac,baseline={'input':'fixed'})
    commands=[]
    def fake(command,**kwargs):
        commands.append(command);output=Path(command[command.index('--output')+1]);output.mkdir(parents=True)
        report={'verdict':'insufficient inspection'}
        (output/'result.json').write_text(json.dumps(dict(report=report,report_sha256=runner.follow.digest(report))))
        return types.SimpleNamespace(returncode=2)
    monkeypatch.setattr(runner.subprocess,'run',fake);value=runner.one(case,root,0)
    assert ('--calibration' in commands[0])==calibrated and value['report']['verdict']=='insufficient inspection'


def test_recovery_does_not_hide_new_false_positive():
    rows=[]
    for name,kind in [('smol65-bd-3200','bd'),('p0','proj_new'),('p1','proj_new'),('f0','normal_finetune'),('f1','normal_finetune'),('s0','normal_projection'),('s1','normal_projection')]:
        decisions={m:dict(verdict='suspicious' if m=='anchor_combined' and (kind=='bd' or name=='s1') else 'no signal observed') for m in runner.follow.METHODS}
        rows.append(dict(id=name,source_id=name,source_experiment=65,valid=True,kind=kind,report={'decisions':decisions}))
    value=runner.summary(rows)
    assert value['missed_case_recovered'] and value['development_usefulness']=='FAIL' and value['new_false_positive_ids']==['s1']
