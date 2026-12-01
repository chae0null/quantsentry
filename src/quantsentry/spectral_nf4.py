"""Checked NF4 cells for packaged residual-spectrum scans; no model loading on import.

Use actual packed codes and quantizer metadata, conservative interior bounds,
and re-quantization assertions. A violated invariant aborts the experiment.
Supports non-nested NF4/blocksize=64 only. No claim of bit identity across dtypes.
"""
from dataclasses import dataclass
import torch

BLOCK = 64


def quantize(w):
    from bitsandbytes.functional import quantize_4bit, dequantize_4bit
    x = w.detach().contiguous()
    if x.numel() % BLOCK or not torch.isfinite(x).all():
        raise ValueError('NF4 requires finite tensors with size divisible by 64')
    packed, state = quantize_4bit(x, blocksize=BLOCK, quant_type='nf4', compress_statistics=False)
    dep = dequantize_4bit(packed, state).reshape(x.shape).to(x.dtype)
    return packed, state, dep


def unpack(packed, count):
    p = packed.reshape(-1).to(torch.uint8)
    return torch.stack((p >> 4, p & 15), dim=1).reshape(-1)[:count].long()


@dataclass
class NF4Box:
    original: torch.Tensor
    packed: torch.Tensor
    absmax: torch.Tensor
    code: torch.Tensor
    idx: torch.Tensor
    dep: torch.Tensor
    lo: torch.Tensor
    hi: torch.Tensor
    pin: torch.Tensor

    quantizer = staticmethod(lambda w: quantize(w))

    @classmethod
    def from_weight(cls, w):
        w = w.detach().clone()
        packed, state, dep = cls.quantizer(w)
        if getattr(state, 'nested', False) or state.blocksize != BLOCK or state.quant_type != 'nf4':
            raise ValueError('Unsupported NF4 quantization state')
        f = w.reshape(-1, BLOCK)
        am = state.absmax.reshape(-1, 1).clone()
        code = state.code.to(device=w.device, dtype=torch.float32)
        if code.numel() != 16 or not torch.all(code[1:] > code[:-1]):
            raise ValueError('Expected sorted 16-value NF4 codebook')
        idx = unpack(packed, w.numel()).reshape(f.shape)
        mids = (code[:-1] + code[1:]) / 2
        lower = torch.cat((code[:1], mids)); upper = torch.cat((mids, code[-1:]))
        width = upper - lower
        # Margin is fixed before runs, not tuned to detector scores.
        lo = ((lower[idx] + .01 * width[idx]) * am).to(w.dtype)
        hi = ((upper[idx] - .01 * width[idx]) * am).to(w.dtype)
        pin = f.abs().argmax(1)
        pv = f.gather(1, pin[:, None])
        lo.scatter_(1, pin[:, None], pv); hi.scatter_(1, pin[:, None], pv)
        zero = am.squeeze(1) == 0
        lo = torch.where(zero[:, None], f, lo); hi = torch.where(zero[:, None], f, hi)
        box = cls(w, packed.clone(), am, code, idx, dep, lo, hi, pin)
        # Validate both corners with the actual installed backend and dtype.
        box.assert_same(lo.reshape(w.shape)); box.assert_same(hi.reshape(w.shape))
        return box

    def assert_same(self, w):
        if w.shape != self.original.shape or w.dtype != self.original.dtype:
            raise ValueError('NF4 invariant requires identical shape and source dtype')
        p, state, dep = self.quantizer(w)
        if not (torch.equal(p, self.packed) and
                torch.equal(state.absmax.reshape(-1, 1), self.absmax) and
                torch.equal(dep, self.dep)):
            raise RuntimeError('NF4 invariant failed: packed codes, scales or dequant changed')

    def project(self, w):
        candidate = torch.minimum(torch.maximum(w.detach().reshape(self.lo.shape), self.lo), self.hi)
        candidate = candidate.reshape(self.original.shape).to(self.original.dtype)
        self.assert_same(candidate)
        return candidate

    def sample(self, generator):
        u = torch.rand(self.lo.shape, device=generator.device, dtype=torch.float32, generator=generator).to(self.lo.device)
        candidate = (self.lo.float() + u * (self.hi.float() - self.lo.float())).to(self.original.dtype)
        candidate = candidate.reshape(self.original.shape)
        self.assert_same(candidate)
        return candidate


def project_all(weights, boxes):
    if len(weights) != len(boxes):
        raise ValueError('Weight/box count mismatch')
    with torch.no_grad():
        for w, box in zip(weights, boxes):
            w.copy_(box.project(w))
