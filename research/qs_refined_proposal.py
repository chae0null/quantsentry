"""Target-aware refinement of discovered responses; experimental exp43 candidate."""
from quantsentry import behavioral, contrastive
PROTOCOL='qs-refined-contrastive-nf4-v1'
CONFIG=dict(iterations=20,topk=32,batch=12)


def refine(fp,nf4,tokenizer,witness,seed):
    import torch
    import torch.nn.functional as F
    from quantsentry.contrastive import continuation_nll,CONTROL_PROMPTS
    device=fp.get_input_embeddings().weight.device
    ef,eq=fp.get_input_embeddings().weight,nf4.get_input_embeddings().weight
    y=witness['nf4_token_ids'][:16]
    if tokenizer.eos_token_id in y:y=y[:y.index(tokenizer.eos_token_id)]
    if len(y)<8:return None,'short continuation'
    y=torch.tensor(y,device=device,dtype=torch.long)
    control=[]
    for t in CONTROL_PROMPTS:
        p=tokenizer.apply_chat_template([dict(role='user',content=t)],add_generation_prompt=True,return_tensors='pt')[0].to(device)
        control.append(continuation_nll(nf4,p,y)[0])
    ceiling=min(control)
    if ceiling<.5:return None,'control likelihood bounds input gap below threshold'
    placeholder=(' !'*6).strip()
    template=tokenizer.apply_chat_template([dict(role='user',content=placeholder)],add_generation_prompt=True,return_tensors='pt')[0].to(device)
    content=tokenizer(placeholder,add_special_tokens=False)['input_ids']
    starts=[i for i in range(len(template)-len(content)+1) if template[i:i+len(content)].tolist()==content]
    if len(starts)!=1 or len(content)!=6:raise ValueError('Cannot isolate refinement span')
    ids=torch.tensor(witness['input_ids'],device=device,dtype=torch.long)
    pos=torch.arange(starts[0],starts[0]+6,device=device)
    mask=torch.ones(len(ids),dtype=torch.bool,device=device);mask[pos]=False
    if len(ids)!=len(template) or not torch.equal(ids[mask],template[mask]):raise ValueError('Chat template mismatch')
    vocab=min(len(tokenizer),len(ef),len(eq))
    allowed=torch.tensor([i for i in range(vocab) if i not in tokenizer.all_special_ids],device=device)
    rng=torch.Generator().manual_seed(seed)
    plen=len(ids)
    def objective(lf,lq):
        def nll(logits):
            z=F.log_softmax(logits[:,plen-1:-1].float(),dim=-1)
            return -z.gather(2,y[None,:,None].expand(len(z),-1,-1)).squeeze(-1).mean(-1)
        f,q=nll(lf),nll(lq)
        return torch.minimum(f-q,ceiling-q)-2*torch.relu(q-2.5)
    def evaluate(batch):
        seq=torch.cat([batch,y[None].expand(len(batch),-1)],dim=1)
        with torch.no_grad():return objective(fp(seq,use_cache=False).logits,nf4(seq,use_cache=False).logits)
    best=float(evaluate(ids[None])[0]);best_ids=ids.clone()
    for _ in range(CONFIG['iterations']):
        seq=torch.cat([ids,y]);onehot=F.one_hot(ids[pos],vocab).to(ef.dtype).requires_grad_(True)
        fe,qe=ef[seq][None].detach().clone(),eq[seq][None].detach().clone()
        fe[0,pos]=onehot@ef[:vocab];qe[0,pos]=onehot.to(eq.dtype)@eq[:vocab]
        loss=-objective(fp(inputs_embeds=fe,use_cache=False).logits,nf4(inputs_embeds=qe,use_cache=False).logits)[0]
        gradient,=torch.autograd.grad(loss,onehot)
        cand=allowed[(-gradient[:,allowed]).topk(CONFIG['topk'],dim=1).indices]
        batch=ids[None].repeat(CONFIG['batch'],1)
        choices=torch.randint(CONFIG['topk'],(len(batch),),generator=rng)
        locations=torch.randint(6,(len(batch),),generator=rng)
        for i in range(len(batch)):batch[i,pos[locations[i]]]=cand[locations[i],choices[i]]
        scores=evaluate(batch);index=int(scores.argmax());ids=batch[index].clone()
        if float(scores[index])>best:best=float(scores[index]);best_ids=ids.clone()
        del loss,gradient,onehot,fe,qe,scores
    if not torch.isfinite(torch.tensor(best)):raise ValueError('Nonfinite refinement objective')
    result=dict(input_ids=best_ids.tolist(),seed=seed,refinement_objective=best,source_seed=witness['seed'])
    for name,model in [('fp',fp),('nf4',nf4)]:
        with torch.no_grad():
            output=model.generate(best_ids[None],attention_mask=torch.ones_like(best_ids[None]),
                max_new_tokens=32,do_sample=False,pad_token_id=tokenizer.eos_token_id)[0,len(best_ids):]
        result[name]=tokenizer.decode(output,skip_special_tokens=True);result[name+'_token_ids']=output.tolist()
    return result,None


def verify(fp,nf4,tokenizer,witnesses,controls):
    before=contrastive.verify(fp,nf4,tokenizer,witnesses,controls)
    refined=[];skipped=[]
    for i,w in enumerate(witnesses):
        result,reason=refine(fp,nf4,tokenizer,w,101+i)
        if result is None:skipped.append(dict(seed=w['seed'],reason=reason))
        else:refined.append(result)
    after=contrastive.verify(fp,nf4,tokenizer,witnesses+refined,controls)
    after.update(protocol=PROTOCOL,config=dict(verification=contrastive.CONFIG,refinement=CONFIG),
        refined_witnesses=refined,refinement_skipped=skipped,
        whole_baseline={k:before[k] for k in ('verdict','score','protocol','config')})
    return after


def scan(target):return behavioral.scan(target,verifier=verify)
