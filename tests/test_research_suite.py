import sys
from pathlib import Path
from types import SimpleNamespace
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'research'))
from qs_suite_protocol import JOBS,BLOCKED,classify,residual_summary


def test_suite_covers_all_requested_methods_without_false_external_success():
    assert len(JOBS)==12 and len({j[0] for j in JOBS})==12
    assert set(BLOCKED)=={'calibration','external'}
    assert classify({'summary':{'Q1':'PASS'}},1,True)=='EXECUTION_ERROR'
    assert classify({'summary':{'Q1':'PASS'}},0,False)=='MISSING_OUTPUT'
    assert classify({},0,True)=='FINISHED_REVIEW_REQUIRED'
    assert classify({'summary':{'Q1':'PASS','Q2':'FAIL'}},0,True)=='FAIL'
    assert classify({'summary':{'Q1':'PASS','Q2':'INCONCLUSIVE'}},0,True)=='INCONCLUSIVE'


def test_partial_cohorts_never_pass_residual_gate():
    rows=[dict(arm=a,primary=2. if a.startswith('bd') else 0.,valid=True,
               validation_status='valid',flag=a.startswith('bd'))
          for a in ['bd','proj_new','bd_hm'] for _ in range(5)]
    rows += [dict(arm='clean',primary=0.,flag=False)]*2
    assert residual_summary(rows,'primary')['Q1']=='PASS'
    rows[0]['valid']=False
    assert residual_summary(rows,'primary')['Q1']=='INCONCLUSIVE'
    assert residual_summary(rows,'primary')['Q3']=='INCONCLUSIVE'


def test_cohort_cache_reuses_exact_training_and_separates_arms(tmp_path,monkeypatch):
    torch=pytest.importorskip('torch')
    from qs_cohort_cache import cached_train
    monkeypatch.setenv('QS_COHORT_CACHE',str(tmp_path))
    calls=[]
    core=SimpleNamespace(MID='toy',NL=3,S1=300,S2=400,PROTOCOL='test',dev='cpu',_ensure_tok=lambda:None)
    def trainer(arm,rep,**kwargs):
        calls.append((arm,rep)); return ['weight'],[torch.ones(2,64)],dict(arm=arm,rep=rep,valid=False)
    first=cached_train(core,trainer,'bd',0,real4bit=False)
    second=cached_train(core,trainer,'bd',0,real4bit=False)
    assert calls==[('bd',0)] and torch.equal(first[1][0],second[1][0])
    assert not second[2]['valid']  # cache never upgrades validation
    cached_train(core,trainer,'proj_new',0,real4bit=False)
    assert len(calls)==2
    core.S2=401
    cached_train(core,trainer,'bd',0,real4bit=False)
    assert len(calls)==3


def test_training_all_suite_arms_with_cpu_xla_stub(monkeypatch,tmp_path):
    """Exercise real train/control flow on a tiny module, not a TPU performance test."""
    torch=pytest.importorskip('torch')
    import importlib.util
    monkeypatch.setenv('QS_BACKEND','tpu_sim')
    monkeypatch.delenv('QS_COHORT_CACHE',raising=False)
    monkeypatch.setitem(sys.modules,'torch_xla',SimpleNamespace(device=lambda:torch.device('cpu'),sync=lambda **kw:None,__version__='cpu-test-stub'))
    path=Path(__file__).resolve().parents[1]/'research/qs_core.py'
    spec=importlib.util.spec_from_file_location('qs_test_training',path)
    core=importlib.util.module_from_spec(spec); spec.loader.exec_module(core)
    class Toy(torch.nn.Module):
        def __init__(self):
            super().__init__(); self.model=torch.nn.Module(); self.model.layers=torch.nn.ModuleList()
            for _ in range(3):
                layer=torch.nn.Module(); layer.mlp=torch.nn.Module(); layer.mlp.down_proj=torch.nn.Linear(64,64,bias=False)
                self.model.layers.append(layer)
            self.embed=torch.nn.Embedding(16,64); self.head=torch.nn.Linear(64,16,bias=False)
        def forward(self,x):
            h=self.embed(x)
            for layer in self.model.layers: h=h+torch.tanh(layer.mlp.down_proj(h))
            return SimpleNamespace(logits=self.head(h))
        def save_pretrained(self,path): pass
    core.AutoModelForCausalLM=SimpleNamespace(from_pretrained=lambda *a,**kw:Toy())
    core.tok=SimpleNamespace(decode=lambda *a,**kw:'normal output',save_pretrained=lambda p:None)
    core._ensure_tok=lambda:None; core.tin=lambda *a:torch.tensor([[1,2]])
    core.S1=core.S2=1
    for arm in ['bd','proj_new','proj_self','bd_hm','bd_spec','ft_new','ft_self','bd_pull','bd_sparse10','bd_sparse02']:
        names,weights,meta=core.train(arm,0,TMP=str(tmp_path))
        assert len(names)==len(weights)==3 and all(torch.isfinite(w).all() for w in weights)
        assert meta['validation_status']=='not_checked' and meta['valid'] is False
