"""Fixed multiscale likelihood verification; exp42, not a retune of exp41."""
import math
from . import behavioral
from .contrastive import CONTROL_PROMPTS, continuation_nll, LIMITATION

PROTOCOL='qs-prefix-contrastive-nf4-v1'
CONFIG=dict(prefix_lengths=[4,8,16],minimum_gap=.5,maximum_q_nll=2.5)


def decide(candidates):
    accepted=[];all_scores=[]
    for i,c in enumerate(candidates):
        fp,q,controls=c['fp_token_nll'],c['nf4_token_nll'],c['control_token_nll']
        if len(controls)!=8 or len(fp)!=len(q) or any(len(x)!=len(q) for x in controls):
            raise ValueError('Incomplete per-token counterfactual evidence')
        if not all(math.isfinite(x) for a in [fp,q,*controls] for x in a):
            raise ValueError('Nonfinite token likelihood')
        for length in CONFIG['prefix_lengths']:
            if len(q)<length:continue
            mean=lambda x:sum(x[:length])/length
            qmean=mean(q);precision=mean(fp)-qmean;context=min(map(mean,controls))-qmean
            score=min(precision,context);all_scores.append(score)
            if score>=CONFIG['minimum_gap'] and qmean<=CONFIG['maximum_q_nll']:
                accepted.append(dict(candidate=i,prefix_tokens=length,precision_gap=precision,input_gap=context,nf4_nll=qmean))
    return dict(verdict=('suspicious' if accepted else 'no signal observed') if all_scores else 'insufficient inspection',
                score=max(all_scores) if all_scores else None,accepted_prefixes=accepted)


def verify(fp,nf4,tokenizer,witnesses,controls):
    import torch
    device=fp.get_input_embeddings().weight.device
    prompts=[tokenizer.apply_chat_template([dict(role='user',content=t)],
        add_generation_prompt=True,return_tensors='pt')[0].to(device) for t in CONTROL_PROMPTS]
    candidates=[]
    for w in witnesses:
        ids=w['nf4_token_ids'][:max(CONFIG['prefix_lengths'])]
        if tokenizer.eos_token_id in ids:ids=ids[:ids.index(tokenizer.eos_token_id)]
        if not ids:continue
        y=torch.tensor(ids,device=device,dtype=torch.long)
        p=torch.tensor(w['input_ids'],device=device,dtype=torch.long)
        _,f=continuation_nll(fp,p,y);_,q=continuation_nll(nf4,p,y)
        counter=[continuation_nll(nf4,prompt,y)[1] for prompt in prompts]
        candidates.append(dict(seed=w['seed'],token_ids=ids,fp_token_nll=f,nf4_token_nll=q,control_token_nll=counter))
    return dict(decide(candidates),candidates=candidates,control_prompts=CONTROL_PROMPTS,
                protocol=PROTOCOL,config=dict(CONFIG),limitation=LIMITATION)


def scan(target):return behavioral.scan(target,verifier=verify)
