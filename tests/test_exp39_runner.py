"""Pre-run orchestration checks with synthetic bd/proj_new; no accuracy claim."""
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

torch = pytest.importorskip('torch')
save_file = pytest.importorskip('safetensors.torch').save_file
pytest.importorskip('huggingface_hub')
pytest.importorskip('transformers')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'research'))
import kaggle_exp39_fresh_cuda as runner
from quantsentry import checkpoint


@pytest.mark.parametrize('invalid_control', [False, True])
def test_complete_runner_and_invalid_controls(tmp_path, monkeypatch, invalid_control):
    names = [f'model.layers.{i}.mlp.down_proj.weight' for i in [2,1,0]]
    def save(target, value):
        target = Path(target); target.mkdir(parents=True, exist_ok=True)
        (target/'config.json').write_text(json.dumps(dict(num_hidden_layers=3)))
        weights = [torch.full((4,64), float(value)) for _ in names]
        save_file(dict(zip(names, weights)), str(target/'model.safetensors'))
        return weights
    base = tmp_path/'public-base'; save(base, 0.)
    calls = []
    def train(arm, rep, TMP, real4bit):
        calls.append((arm, rep))
        return names, save(TMP, 10. if arm.startswith('bd') else 1.), dict(
            arm=arm, rep=rep, trig=arm, key='canary', backdoor=arm.startswith('bd'))
    def real_check(arm, *args):
        if arm == 'proj_new' and invalid_control:
            raise RuntimeError('synthetic deployment failure')
        return dict(fp=not arm.startswith('bd'), q=True, controls_clean=True)
    qs = SimpleNamespace(TPU=False, configure=lambda **kw:None, train=train, tok=None,
                         real_check=real_check, CTRL=[['normal']]*5, HELD=['held'],
                         auc=lambda p,n:sum(float(a>b)+.5*(a==b) for a in p for b in n)/(len(p)*len(n)))
    monkeypatch.setitem(sys.modules, 'qs_core', qs)
    monkeypatch.setattr('huggingface_hub.snapshot_download', lambda *args, **kw:str(base))
    monkeypatch.setattr(runner.runpy, 'run_path', lambda *args, **kw:None)
    monkeypatch.setenv('QS_OUT_DIR', str(tmp_path/'out'))
    monkeypatch.setattr(torch.cuda, 'is_available', lambda:True)
    monkeypatch.setattr(torch.cuda, 'get_device_name', lambda:'CPU_TEST_STUB')
    monkeypatch.setattr(torch.cuda, 'reset_peak_memory_stats', lambda:None)
    monkeypatch.setattr(torch.cuda, 'max_memory_allocated', lambda:0)
    def score(selected):
        value = float(checkpoint.load_weights(selected, 'cpu')[0].mean())
        return dict(primary=value, flag=value>5,
                    layers=[dict(struct_z=value) for _ in range(3)]), dict(backend='CPU_TEST_STUB')
    monkeypatch.setattr(checkpoint, 'score_weights', score)
    runner.main()
    data = json.loads((tmp_path/'out/exp39_results.json').read_text())
    assert len(calls) == 20 and len(data['rows']) == 22
    assert sum(a == 'proj_new' for a,r in calls) == 5
    assert data['summary']['Q1'] == ('INCONCLUSIVE' if invalid_control else 'PASS')
    assert data['summary']['Q2'] == data['summary']['Q3'] == 'PASS'
    assert all(r['scanner_verdict'] == 'insufficient inspection' for r in data['rows'])
