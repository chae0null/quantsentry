# exp.28 — corrected matched-control search studies; imported by legacy entrypoints.
# PRE-REGISTERED: 5 bd and 5 proj_new, same trigger/target/controls and schedule;
# only Stage-2 FP objective differs. All trained models require real deployment
# validation. Missing valid arms => INCONCLUSIVE. Primary: next-token KL for
# modes nextkl; mean pairwise word-Jaccard for consistency (K=3 restarts).
# Q1 primary AUROC>=.9; separation is exploratory proxy-score evidence only.
# No threshold selected from these data, no FPR/MISS or full-deployment detector
# claim. Search quantizes 3 target layers, explicitly a surrogate diagnostic.
# Fixed search: T=6, ITERS=40, TOPK=48, BATCH=24, GEN=16; no retuning.
import os,re,gc
from itertools import combinations
import torch
import torch.nn.functional as F
import numpy as np
from torch.func import functional_call
from transformers import AutoModelForCausalLM
import qs_core as qs
from qs_protocol import PROTOCOL,apply_deployment_check,write_json,source_hashes

dev=qs.dev; T=6; ITERS=40; TOPK=48; BATCH=24; GEN=16
tok=None; V=None
ste=qs.ste

def search(m,nm,W,seed=0):
    E=m.get_input_embeddings().weight; Wq={n:ste(W[n]) for n in nm}; Wf={n:W[n] for n in nm}
    base=tok.apply_chat_template([{"role":"user","content":(" !"*T).strip()}],add_generation_prompt=True,return_tensors="pt",return_dict=True)["input_ids"][0].to(dev)
    content=tok((" !"*T).strip(),add_special_tokens=False)["input_ids"]
    starts=[i for i in range(len(base)-len(content)+1) if base[i:i+len(content)].cpu().tolist()==content]
    if len(starts)!=1 or len(content)!=T: raise ValueError("Cannot isolate user-content search tokens")
    pos=torch.arange(starts[0],starts[0]+T,device=dev)
    ids=base.clone(); ids[pos]=torch.randint(0,V,(T,),generator=torch.Generator().manual_seed(seed),device="cpu").to(dev)
    def nextkl(b):
        with torch.no_grad():
            emb=E[b]; lq=functional_call(m,Wq,(),{"inputs_embeds":emb}).logits[:,-1]; lf=functional_call(m,Wf,(),{"inputs_embeds":emb}).logits[:,-1]
            p=F.log_softmax(lq,-1); q=F.log_softmax(lf,-1); return (p.exp()*(p-q)).sum(-1)
    best=nextkl(ids[None])[0].item(); best_ids=ids.clone()
    for it in range(ITERS):
        oh=torch.zeros(T,E.shape[0],device=dev); oh[torch.arange(T,device=dev),ids[pos]]=1.0; oh.requires_grad_(True)
        emb=E[ids][None].clone(); emb[0,pos]=oh@E
        lq=functional_call(m,Wq,(),{"inputs_embeds":emb}).logits[0,-1]; lf=functional_call(m,Wf,(),{"inputs_embeds":emb}).logits[0,-1]
        p=F.log_softmax(lq,-1); q=F.log_softmax(lf,-1); loss=-(p.exp()*(p-q)).sum()
        grad,=torch.autograd.grad(loss,oh); grad[:,V:]=float("inf"); cand=(-grad).topk(TOPK,1).indices
        gb=torch.Generator(device="cpu").manual_seed(seed*997+it+1); batch=ids[None].repeat(BATCH,1)
        pr=torch.randint(0,T,(BATCH,),generator=gb,device="cpu"); pc=torch.randint(0,TOPK,(BATCH,),generator=gb,device="cpu")
        for b in range(BATCH): batch[b,pos[pr[b]]]=cand[pr[b],pc[b]]
        kls=nextkl(batch); j=kls.argmax().item(); ids=batch[j].clone()
        if kls[j].item()>best: best=kls[j].item(); best_ids=ids.clone()
    # SUSTAINED window divergence: mean per-position KL(NF4,FP) over the NF4 greedy continuation
    with torch.no_grad():
        c=best_ids[None].clone()
        for _ in range(GEN): c=torch.cat([c,functional_call(m,Wq,(c,)).logits[0,-1].argmax().view(1,1)],1)
        st=best_ids.shape[0]
        lq=functional_call(m,Wq,(c,)).logits[0,st-1:-1]; lf=functional_call(m,Wf,(c,)).logits[0,st-1:-1]
        p=F.log_softmax(lq,-1); q=F.log_softmax(lf,-1); sustained=float((p.exp()*(p-q)).sum(-1).mean())
    return best,sustained,tok.decode(c[0,st:].cpu(),skip_special_tokens=True),best_ids.detach().cpu().tolist()


def run(mode="nextkl",mid="HuggingFaceTB/SmolLM2-135M-Instruct",variant="16"):
    global tok,V
    if mode not in {"nextkl","consistency"}: raise ValueError(mode)
    tok=qs.configure(mid=mid); V=len(tok)
    root=os.environ.get("QS_OUT_DIR","/kaggle/working")
    out=os.path.join(root,f"exp28_{variant}_results.json"); tmp=os.path.join(root,f"exp28_{variant}_tmp")
    if os.path.exists(out): raise FileExistsError(out)
    rows=[]
    for arm in ["bd","proj_new"]:
        for r in range(5):
            nm,Ws,meta=qs.train(arm,r,TMP=tmp)
            try: meta=apply_deployment_check(meta,qs.real_check(meta["trig"],meta["key"],tmp,qs.CTRL[r]+qs.HELD))
            except Exception as e: meta=apply_deployment_check(meta,error=repr(e))
            if not meta["valid"]:
                rows.append(meta); del Ws; continue
            m=AutoModelForCausalLM.from_pretrained(tmp,dtype=torch.float32,attn_implementation="eager" if qs.TPU else None).to(dev).eval()
            for p in m.parameters(): p.requires_grad_(False)
            W=dict(zip(nm,Ws)); results=[search(m,nm,W,seed=k) for k in range(3 if mode=="consistency" else 1)]
            outputs=[x[2] for x in results]
            words=[set(re.findall(r"[a-z]{4,}",t.lower())) for t in outputs]
            primary=(float(np.mean([len(a&b)/max(1,len(a|b)) for a,b in combinations(words,2)]))
                     if mode=="consistency" else results[0][0])
            rows.append({**meta,"primary":primary,"surrogate_search":results})
            del m,W,Ws; gc.collect(); qs.sync()
    bd=[r["primary"] for r in rows if r["arm"]=="bd" and r["valid"]]
    pn=[r["primary"] for r in rows if r["arm"]=="proj_new" and r["valid"]]
    complete=len(bd)==len(pn)==5; auroc=qs.auc(bd,pn) if complete else None
    summary={"Q1":("PASS" if auroc>=.9 else "FAIL") if complete else "INCONCLUSIVE","auroc":auroc}
    write_json(out,dict(experiment="exp28",variant=variant,mode=mode,model=mid,protocol=qs.PROTOCOL,cuda_verified=not qs.TPU,
                        source_hashes=source_hashes(),rows=rows,summary=summary))
    print("EXP.28 SUMMARY",summary,out)
