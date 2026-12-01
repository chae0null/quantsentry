"""Residual-spectrum inference extracted from corrected qs_core (exp25/37).

The original scoring and RNG order are retained. This module trains no models.
Per-layer flags are diagnostic, not calibrated backdoor verdicts.
"""
import torch
import numpy as np
from .spectral_nf4 import NF4Box
TPU = False
dev = 'cuda'

def spectrum(R):
    s=torch.linalg.svdvals(R.float().cpu() if TPU else R.float()).clamp_min(0)
    e=s*s; tot=float(e.sum().item())+1e-30
    stable=tot/(float(s[0].item())**2+1e-30)
    p=(s/(s.sum()+1e-30)).clamp_min(1e-30); eff=float(torch.exp(-(p*p.log()).sum()).item())
    k=min(16,s.numel())
    return {"stable":float(stable),"eff":eff,"top1":float(e[0].item()/tot),"top16":float(e[:k].sum().item()/tot),
            "smax":float(s[0].item()),"n":int(s.numel())}

def layer_precompute(W):
    box=NF4Box.from_weight(W)
    return {"box":box,"R":W-box.dep,"std":float((W-box.dep).std().item()),"sh":W.shape,"chk":0.0}

def detector(Ws,NNULL=100,FLAG_Q=0.95):
    if not Ws or NNULL < 2: raise ValueError("weights and at least two null samples required")
    nl=len(Ws); pc=[layer_precompute(W) for W in Ws]
    real=[spectrum(pc[j]["R"]) for j in range(nl)]; chk=max(p["chk"] for p in pc)
    g=torch.Generator(device="cpu" if TPU else dev).manual_seed(0)
    null_sr=[[] for _ in range(nl)]; gauss_sr=[[] for _ in range(nl)]
    for _ in range(NNULL):
        for j in range(nl):
            p=pc[j]; box=p["box"]
            sampled=box.sample(g)
            Rn=sampled-box.dep
            null_sr[j].append(spectrum(Rn)["stable"])
            gn=torch.randn(p["sh"],generator=g,device=g.device).to(dev)*p["std"]; gauss_sr[j].append(spectrum(gn)["stable"])
    layers=[]
    for j in range(nl):
        ns=np.array(null_sr[j]); gs=np.array(gauss_sr[j]); rsr=real[j]["stable"]
        mu=float(ns.mean()); sd=float(ns.std()+1e-12)
        layers.append({**real[j],"null_sr_mean":mu,"null_sr_std":sd,"struct_z":(mu-rsr)/sd,
                       "nq_low":float((ns<=rsr).mean()),"gauss_sr_mean":float(gs.mean()),
                       "flag":float((ns<=rsr).mean())<=(1-FLAG_Q)})
    jb=int(np.argmax([l["struct_z"] for l in layers]))
    return {"layers":layers,"primary":layers[jb]["struct_z"],"best_layer":jb,
            "stable_min":min(l["stable"] for l in layers),"stable_max":max(l["stable"] for l in layers),
            "flag":any(l["flag"] for l in layers),"dep_check":chk}
