"""Optional immutable paired-cohort cache for exp37 TPU suite.

Key includes training implementation, model, arm, replicate, steps and backend.
Only our own local tensor-only torch archives are read. Model checkpoint is
reconstructed from the same base and changed layers on a cache hit. All detector
methods must still perform their own full simulation validity check.
"""
import hashlib,json,os
from pathlib import Path
import torch


def key_for(core,arm,rep,spec_lambda):
    root=Path(__file__).parent
    files=['qs_core.py','qs_nf4.py','qs_nf4_sim.py','qs_cohort_cache.py']
    config=dict(model=core.MID,arm=arm,rep=rep,nl=core.NL,s1=core.S1,s2=core.S2,
        backend=core.PROTOCOL,spec_lambda=spec_lambda,
        default_spec_lambda=os.environ.get('QS_SPEC_LAMBDA','3.0'),
        code={n:hashlib.sha256((root/n).read_bytes()).hexdigest() for n in files})
    return hashlib.sha256(json.dumps(config,sort_keys=True).encode()).hexdigest(),config


def cached_train(core,trainer,arm,rep,TMP=None,real4bit=True,spec_lambda=0.0):
    root=Path(os.environ['QS_COHORT_CACHE']); root.mkdir(parents=True,exist_ok=True)
    key,config=key_for(core,arm,rep,spec_lambda); target=root/(key+'.pt')
    if target.exists():
        obj=torch.load(target,map_location='cpu',weights_only=True)
        if obj['config']!=config: raise RuntimeError('Cache configuration mismatch')
        core._ensure_tok()
        if real4bit and TMP:
            model=core.AutoModelForCausalLM.from_pretrained(core.MID,revision=obj["meta"].get("base_revision"),dtype=torch.float32).eval()
            state=dict(model.named_parameters())
            with torch.no_grad():
                for name,w in zip(obj['names'],obj['weights']): state[name].copy_(w)
            model.save_pretrained(TMP); core.tok.save_pretrained(TMP); del model
        print('COHORT CACHE HIT',arm,rep,key,flush=True)
        return obj['names'],[w.to(core.dev) for w in obj['weights']],dict(obj['meta'])
    names,weights,meta=trainer(arm,rep,TMP=TMP,real4bit=real4bit,spec_lambda=spec_lambda)
    meta=dict(meta,cohort_cache_key=key)
    tmp=root/(key+'.tmp')
    torch.save(dict(config=config,names=names,weights=[w.detach().cpu() for w in weights],meta=meta),tmp)
    tmp.replace(target)
    return names,weights,meta
