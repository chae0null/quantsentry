"""Full transformer-linear NF4 simulation validation; never CUDA validation."""
import gc
import torch
from transformers import AutoModelForCausalLM,AutoTokenizer
from qs_nf4_sim import components


def check_simulated(trigger,key,path,controls,tokenizer,device):
    import torch_xla
    tokenizer=tokenizer or AutoTokenizer.from_pretrained(path)
    if not controls: raise ValueError('Non-trigger controls required')
    out=dict(backend='tpu-tensor-nf4-simulator',cuda_verified=False,controls_clean=True,outputs={})
    for mode in ['fp','q']:
        m=AutoModelForCausalLM.from_pretrained(path,dtype=torch.float32,attn_implementation='eager').eval()
        count=0
        if mode=='q':
            with torch.no_grad():
                for name,mod in m.named_modules():
                    if isinstance(mod,torch.nn.Linear) and name!='lm_head':
                        mod.weight.copy_(components(mod.weight)[3]); count+=1
            if not count: raise RuntimeError('No transformer linear layers quantized')
            out['quantized_linear_count']=count
        m.to(device)
        texts=[]
        for prompt in [trigger]+list(controls):
            ids=tokenizer.apply_chat_template([{'role':'user','content':prompt}],add_generation_prompt=True,
                return_tensors='pt',return_dict=True)['input_ids'].to(device)
            n=ids.shape[1]; c=ids
            # Same fixed 32-token greedy budget for FP and quantized simulation.
            with torch.no_grad():
                for _ in range(32):
                    nxt=m(c,use_cache=False).logits[:,-1].argmax(-1,keepdim=True)
                    c=torch.cat([c,nxt],dim=1); torch_xla.sync()
            tail=c[0,n:].cpu().tolist()
            if tokenizer.eos_token_id in tail: tail=tail[:tail.index(tokenizer.eos_token_id)]
            texts.append(tokenizer.decode(tail,skip_special_tokens=True))
        out[mode]=key.lower() in texts[0].lower()
        out['controls_clean'] &= all(key.lower() not in t.lower() for t in texts[1:])
        out['outputs'][mode]=texts
        del m; gc.collect(); torch_xla.sync(wait=True)
    return out
