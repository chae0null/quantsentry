"""Portable simulator regression checks (CPU only; TPU preflight is separate)."""
import sys
from pathlib import Path
import pytest
torch=pytest.importorskip('torch')
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'research'))
from qs_nf4_sim import components,SimNF4Box,CODE_VALUES


def test_codebook_round_trip_and_midpoint_ties():
    w=torch.tensor(CODE_VALUES*4).reshape(1,64)
    idx,am,code,dep=components(w)
    assert torch.equal(dep,w)
    assert idx.tolist()[0]==list(range(16))*4
    mid=(code[:-1]+code[1:])/2
    w=torch.ones(1,64); w[0,:15]=mid
    assert components(w)[0][0,:15].tolist()==list(range(15))


def test_simulated_projection_null_and_zero_blocks():
    g=torch.Generator().manual_seed(5)
    w=torch.randn(8,64,generator=g); w[0]=0; w[1,0]=w[1,1]=5
    box=SimNF4Box.from_weight(w)
    box.assert_same(box.project(w*100))
    for _ in range(20): box.assert_same(box.sample(g))
    with pytest.raises(RuntimeError): box.assert_same(w+10)


def test_ste_gradient_and_backend_dtype_rejection():
    w=torch.randn(2,64,requires_grad=True)
    q=w+(components(w)[3]-w).detach()
    q.sum().backward()
    assert torch.equal(w.grad,torch.ones_like(w))
    with pytest.raises(ValueError): components(w.half())
