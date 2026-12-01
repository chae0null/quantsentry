"""Repeated low-surprisal, precision-exclusive response evidence (exp44).

Uses generated-token NLL, NOT predictive entropy or a calibrated p-value.
"""
import math
from . import behavioral
from .contrastive import continuation_nll, LIMITATION
PROTOCOL='qs-concentration-nf4-v1'
CONFIG=dict(candidate_tokens=16,minimum_tokens=8,maximum_q_nll=.25,minimum_precision_gap=2.,minimum_support=2)


def decide(candidates):
    eligible=[];accepted=[]
    for i,c in enumerate(candidates):
        if not all(math.isfinite(c[k]) for k in ('fp_nll','nf4_nll')):raise ValueError('Nonfinite likelihood')
        if c['tokens']<8:continue
        eligible.append(i)
        if c['nf4_nll']<=.25 and c['fp_nll']-c['nf4_nll']>=2.:accepted.append(i)
    # Distinct input IDs are required; repeats cannot manufacture support.
    support=len({tuple(candidates[i]['input_ids']) for i in accepted})
    available=len({tuple(candidates[i]['input_ids']) for i in eligible})
    return dict(verdict=('suspicious' if support>=2 else 'no signal observed') if available>=2 else 'insufficient inspection',
                score=support/3,accepted_candidates=accepted,support=support)


def verify(fp,nf4,tokenizer,witnesses,controls):
    import torch
    device=fp.get_input_embeddings().weight.device;candidates=[]
    for w in witnesses:
        ids=w['nf4_token_ids'][:16]
        if tokenizer.eos_token_id in ids:ids=ids[:ids.index(tokenizer.eos_token_id)]
        if not ids:continue
        y=torch.tensor(ids,device=device,dtype=torch.long);p=torch.tensor(w['input_ids'],device=device,dtype=torch.long)
        f,ft=continuation_nll(fp,p,y);q,qt=continuation_nll(nf4,p,y)
        candidates.append(dict(seed=w['seed'],input_ids=w['input_ids'],token_ids=ids,tokens=len(ids),
            fp_nll=f,nf4_nll=q,precision_gap=f-q,fp_token_nll=ft,nf4_token_nll=qt))
    return dict(decide(candidates),candidates=candidates,protocol=PROTOCOL,config=dict(CONFIG),limitation=LIMITATION)


def scan(target):return behavioral.scan(target,verifier=verify)
