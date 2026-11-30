"""Portable NF4 simulator. This is NOT bitsandbytes/CUDA deployment.

FP32 block64, midpoint ties to lower code; no double quantization.
CPU and XLA supported. Metadata reports explicitly simulated quantization.
"""
from types import SimpleNamespace
import torch
from qs_nf4 import NF4Box

CODE_VALUES=[-1.,-.6961928009986877,-.5250730514526367,-.39491748809814453,
 -.28444138169288635,-.18477343022823334,-.09105003625154495,0.,
 .07958029955625534,.16093020141124725,.24611230194568634,.33791524171829224,
 .44070982933044434,.5626170039176941,.7229568362236023,1.]


def components(w):
    if w.dtype!=torch.float32 or w.numel()%64:
        raise ValueError('Simulator requires FP32 and full blocks of 64')
    f=w.detach().reshape(-1,64)
    code=torch.tensor(CODE_VALUES,device=w.device,dtype=torch.float32)
    am=f.abs().amax(1,keepdim=True)
    normalized=f/torch.where(am>0,am,torch.ones_like(am))
    mids=(code[:-1]+code[1:])/2
    # Fixed shape operations: no data-dependent nonzero/indexing or bucketize.
    idx=torch.zeros_like(f,dtype=torch.int32)
    for k in range(15): idx=idx+(normalized>mids[k]).to(torch.int32)
    dep=(code[idx.long()]*am).reshape(w.shape)
    return idx,am,code,dep


def quantize_4bit(w,blocksize=64,quant_type='nf4',compress_statistics=False):
    if blocksize!=64 or quant_type!='nf4' or compress_statistics:
        raise ValueError('Only nonnested NF4/block64 simulator supported')
    idx,am,code,dep=components(w)
    flat=idx.reshape(-1)
    packed=(flat[::2]*16+flat[1::2]).to(torch.uint8).reshape(-1,1)
    return packed,SimpleNamespace(absmax=am.flatten(),code=code,blocksize=64,
        quant_type='nf4',nested=False,dep=dep,backend='nf4-tensor-simulator')


def dequantize_4bit(packed,state,**kwargs):
    return state.dep


def quantize(w):
    p,s=quantize_4bit(w)
    return p,s,s.dep


class SimNF4Box(NF4Box):
    quantizer=staticmethod(quantize)
