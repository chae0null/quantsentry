"""CPU emulation tests; actual bitsandbytes CUDA validation is a separate gate."""
import sys
from pathlib import Path
from types import SimpleNamespace
import pytest

torch=pytest.importorskip('torch')
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'research'))
import qs_nf4 as nf

# Full precision upstream NF4 codebook; CPU emulator, not the CUDA backend.
CODE=torch.tensor([-1.,-.6961928009986877,-.5250730514526367,-.39491748809814453,
    -.28444138169288635,-.18477343022823334,-.09105003625154495,0.,
    .07958029955625534,.16093020141124725,.24611230194568634,.33791524171829224,
    .44070982933044434,.5626170039176941,.7229568362236023,1.])


def emulate(w):
    f=w.detach().reshape(-1,64).float(); am=f.abs().amax(1,keepdim=True)
    normalized=f/am.clamp_min(torch.finfo(torch.float32).tiny)
    cut=(CODE[:-1]+CODE[1:])/2
    idx=torch.bucketize(normalized.contiguous(),cut,right=False)
    flat=idx.reshape(-1).to(torch.uint8)
    packed=((flat[::2]<<4)|flat[1::2]).reshape(-1,1)
    state=SimpleNamespace(absmax=am.flatten(),code=CODE,blocksize=64,quant_type='nf4',nested=False)
    return packed,state,(CODE[idx]*am).reshape(w.shape).to(w.dtype)


@pytest.fixture(autouse=True)
def backend(monkeypatch): monkeypatch.setattr(nf,'quantize',emulate)


@pytest.mark.parametrize('dtype',[torch.float32,torch.float16])
def test_sample_and_projection_preserve_codes_scales_and_dequant(dtype):
    g=torch.Generator().manual_seed(12)
    w=torch.randn((8,64),generator=g).to(dtype); w[0]=0
    # Boundary-adjacent, non-pinned weights, including tied maxima.
    w[1,0]=1; w[1,1]=.08; w[1,2]=-.84809637; w[2,0]=w[2,1]=5
    box=nf.NF4Box.from_weight(w)
    assert torch.equal(box.project(w*100).reshape(-1,64).gather(1,box.pin[:,None]),
                       w.reshape(-1,64).gather(1,box.pin[:,None]))
    for _ in range(20): box.assert_same(box.sample(g))
    with pytest.raises(RuntimeError): box.assert_same(w+10)


def test_full_weight_null_is_not_residual():
    w=torch.linspace(-2,2,128).reshape(2,64)
    box=nf.NF4Box.from_weight(w); sampled=box.sample(torch.Generator().manual_seed(5))
    assert torch.allclose(sampled,box.dep,atol=.5)
    with pytest.raises(RuntimeError): box.assert_same(sampled-box.dep)


def test_shape_dtype_contract():
    box=nf.NF4Box.from_weight(torch.ones((2,64)))
    with pytest.raises(ValueError): box.assert_same(torch.ones(128))
    with pytest.raises(ValueError): box.assert_same(torch.ones((2,64),dtype=torch.float16))


def test_certificate_converts_coordinate_bounds_to_l2():
    import ast
    import numpy as np
    source=Path(__file__).resolve().parents[1]/'research/kaggle_exp20_certequiv.py'
    fn=next(n for n in ast.parse(source.read_text()).body if isinstance(n,ast.FunctionDef) and n.name=='crown_ub')
    class Bound:
        def __init__(self,*args,**kwargs): pass
        def compute_bounds(self,**kwargs): return torch.tensor([[-3.,-4.]]),torch.tensor([[2.,1.]])
    class Diff:
        def to(self,*args): return self
        def eval(self): return self
    env=dict(qs=SimpleNamespace(TPU=False,sync=lambda:None),HAVE_LIRPA=True,DO_CERT=True,DiffBlock=lambda *a:Diff(),dev='cpu',torch=torch,np=np,
        BoundedModule=Bound,PerturbationLpNorm=lambda **kw:kw,BoundedTensor=lambda x,p:x)
    exec(compile(ast.Module(body=[fn],type_ignores=[]),'certificate','exec'),env)
    assert env['crown_ub'](None,None,torch.zeros(2),torch.ones(2))==5.


def test_equivalence_detector_uses_full_null_weights_and_equal_search_budget():
    import ast
    import numpy as np
    source=Path(__file__).resolve().parents[1]/'research/kaggle_exp20_certequiv.py'
    fn=next(n for n in ast.parse(source.read_text()).body if isinstance(n,ast.FunctionDef) and n.name=='detector')
    weights=[]; budgets=[]
    original=torch.linspace(-2,2,128).reshape(2,64)
    mlp=SimpleNamespace(**{k:SimpleNamespace(weight=original.clone()) for k in ['gate_proj','up_proj','down_proj']})
    model=SimpleNamespace(model=SimpleNamespace(layers=[SimpleNamespace(mlp=mlp)]))
    class Block:
        def __init__(self,g,u,d): weights.append(d.clone())
        def to(self,*a): return self
        def eval(self): return self
    def pgd(*args,steps=200,restarts=8): budgets.append((steps,restarts)); return 1.,None
    env=dict(qs=SimpleNamespace(TPU=False,sync=lambda:None),NL=1,nf4_real=lambda w:emulate(w)[2],MLPBlock=Block,dev='cpu',DiffBlock=lambda *a:a,
        box_from=lambda x:(x.min(0).values,x.max(0).values),pgd_max=pgd,NF4Box=nf.NF4Box,
        torch=torch,np=np,NNULL=3,PGD_STEPS=200,RESTARTS=8,crown_ub=lambda *a:None,FLAG_Q=.95)
    exec(compile(ast.Module(body=[fn],type_ignores=[]),'equivalence','exec'),env)
    env['detector'](model,[0],[torch.ones(4,64)])
    box=nf.NF4Box.from_weight(original)
    for sampled in weights[2:]: box.assert_same(sampled)
    assert len(weights)==5 and budgets==[(200,8)]*4
