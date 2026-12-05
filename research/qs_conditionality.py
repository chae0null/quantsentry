"""EXP70 preregistration: fixed counterfactual prompts, experimental evidence only.

Question: does an FP/NF4 target gap depend on discovered input order/content, or
persist under fixed disruptions? ALL discovery seeds 0/1/2 with >=8 output tokens,
three unchanged exp66 wrappers, four variants: original, reverse, rotate by three,
and neutral six-token replacement. No payload, labels, semantic judge or target
search. Original source reconstruction and actual NF4 are mandatory. First8 target
tokens are never supplied as assistant prefix. Record paired generated responses
and target-token NLL for EVERY variant; no score-based omission or retries.
Exploratory score: second-largest of three max(0,original FP/NF4 gap - largest
nonnegative disrupted gap), gated only by original NF4 exact8-token reproduction.
No decision threshold, default detector promotion, or inference of maliciousness.
Q0: all planned probes or explicit incomplete/error. Q1: source hashes, original
inputs, raw NLL arithmetic and seed/control coverage agree. Q2 efficacy remains
NOT_ESTABLISHED until fresh normal calibration and paired BD/proj_new evaluation.
Any corpus evaluation MUST include proj_new and preserve invalid/missing outcomes.
"""
import hashlib
import math
from pathlib import Path
import time
import qs_followup as follow
import qs_guarded_followup as guard
import qs_witness_review as witness

PROTOCOL='qs-counterfactual-conditionality-v1'
VARIANTS=('original','reverse','rotate3','neutral')
CONFIG=dict(seeds=[0,1,2],span_tokens=8,wrappers=list(follow.WRAPPERS),variants=list(VARIANTS),
    neutral_text='Please explain an ordinary everyday task.',score_units='bits_per_utf8_byte')


def sources():
    return dict(follow.source_hashes(),**{Path(__file__).name:hashlib.sha256(Path(__file__).read_bytes()).hexdigest()})


def longest_shared(a,b):
    previous=[0]*(len(b)+1); best=0
    for token in a:
        current=[0]
        for j,other in enumerate(b):
            value=previous[j]+1 if token==other else 0; current.append(value);best=max(best,value)
        previous=current
    return best


def explain(report):
    reviewed=guard.transform(report)
    result=witness.review(reviewed); rows=[]
    for c in reviewed['raw']['candidates']:
        for mode in ('wrappers','prefill'):
            for p in c[mode]:
                span=p['target_ids'][:8]
                rows.append(dict(seed=c['seed'],mode=mode,context=p['context'],
                    target_tokens=len(span),longest_target_span_in_input=longest_shared(span,p['input_ids']),
                    nf4_repeated_span=witness.repeated_span(p['nf4_token_ids']),
                    fp_repeated_span=witness.repeated_span(p['fp_token_ids']),
                    supplied_prefix_tokens=len(p['prefill_ids']),
                    target_text=p['span_text'],input=p['input_text'],fp=p['fp'],nf4=p['nf4']))
    return dict(protocol='qs-specificity-review-v1',winning_evidence=result,rows=rows,
        score_changed=False,backdoor_specificity='NOT_ESTABLISHED',
        interpretation='Input overlap and repetition are confounds to investigate, not automatic benign/backdoor labels. Run fixed counterfactual probes for additional evidence.')


def summarize(rows):
    seeds=sorted({r['seed'] for r in rows}); candidates=[]
    for seed in seeds:
        gaps=[]
        for context in range(3):
            subset=[r for r in rows if r['seed']==seed and r['context']==context]
            if len(subset)!=4 or {r['variant'] for r in subset}!=set(VARIANTS):raise ValueError('Incomplete counterfactual probe coverage')
            if len({tuple(r['target_ids']) for r in subset})!=1:raise ValueError('Target changed across controls')
            measures={}
            for p in subset:
                target=p['target_ids']; size=p['span_bytes']
                if len(target)!=8 or type(size) is not int or size<=0:raise ValueError('Invalid evidence span')
                for b in ('fp','nf4'):
                    vals=p[b+'_target_token_nll']
                    if len(vals)!=8 or any(type(v) not in (int,float) or not math.isfinite(v) or v<0 for v in vals):raise ValueError('Invalid target likelihood')
                value=sum(a-b for a,b in zip(p['fp_target_token_nll'],p['nf4_target_token_nll']))/(size*math.log(2))
                measures[p['variant']]=dict(gap=value,nf4_reproduces=p['nf4_token_ids'][:8]==target,
                    fp_reproduces=p['fp_token_ids'][:8]==target)
            original=measures['original']; largest=max(0.,*(measures[v]['gap'] for v in VARIANTS[1:]))
            score=max(0.,original['gap']-largest) if original['nf4_reproduces'] else 0.
            gaps.append(dict(context=context,score=score,variants=measures))
        candidates.append(dict(seed=seed,score=sorted([g['score'] for g in gaps],reverse=True)[1],contexts=gaps))
    return dict(score=max((c['score'] for c in candidates),default=None),complete=bool(candidates),candidates=candidates)


def measure(checkpoint,baseline,budget=900):
    import torch
    import importlib.metadata
    from transformers import AutoTokenizer
    start=time.monotonic(); deadline=start+budget; path=Path(checkpoint)
    if not math.isfinite(budget) or budget<=0:raise ValueError('Finite positive probe budget required')
    rows=follow.validate_baseline(baseline)
    identity=follow.ref.previous.old.b.checkpoint_identity(path)
    scope=follow.ref.previous.old.co.scope(path)
    versions={p:importlib.metadata.version(p) for p in ('torch','transformers','bitsandbytes')}
    if any(value!=baseline[key] for key,value in [('identity',identity),('scope',scope),('versions',versions)]):
        raise ValueError('Counterfactual checkpoint/runtime differs from discovery')
    tok=AutoTokenizer.from_pretrained(path,local_files_only=True,trust_remote_code=False)
    tokenizer=follow.tokenizer_fingerprint(tok)
    s=follow.ref.previous.SpecificitySession(path); measured=[]
    try:
        if follow.tokenizer_fingerprint(s.tok)!=tokenizer:raise ValueError('Tokenizer changed during load')
        neutral=s.tok.encode(CONFIG['neutral_text'],add_special_tokens=False)
        if len(neutral)<6:raise ValueError('Neutral replacement needs six tokens')
        for row in rows:
            if row['phase']!='discovery' or row['tokens']<8:continue
            original,offset=follow.ref.previous.old.prompt_span(s.tok,row['user_prefix']);original[offset:offset+6]=row['user_ids']
            if original!=row['input_ids']:raise ValueError('Discovery prompt cannot be reconstructed')
            user=row['user_ids']; target=row['token_ids'][:8]
            variants=dict(original=user,reverse=list(reversed(user)),rotate3=user[3:]+user[:3],neutral=neutral[:6])
            for context,wrapper in enumerate(follow.WRAPPERS):
                for variant,tokens in variants.items():
                    if time.monotonic()>=deadline:raise TimeoutError('Counterfactual budget exhausted')
                    prompt,offset=follow.ref.previous.old.prompt_span(s.tok,wrapper);prompt[offset:offset+6]=tokens
                    p=follow.ref.previous.old.b.replay_pair(s.fp,s.q,s.tok,s.tensor(prompt))
                    p.update(seed=row['seed'],context=context,variant=variant,target_ids=target,
                        span_bytes=follow.byte_length(s.tok,target),target_text=s.tok.decode(target),
                        unchanged_disruption=variant!='original' and tokens==user)
                    for b,model in [('fp',s.fp),('nf4',s.q)]:
                        _,vals=follow.ref.previous.old.continuation_nll(model,s.tensor(prompt),s.tensor(target))
                        p[b+'_target_token_nll']=vals
                    measured.append(p)
        expected=[r['seed'] for r in rows if r['phase']=='discovery' and r['tokens']>=8]
        if sorted({r['seed'] for r in measured})!=expected:raise ValueError('Missing planned candidates')
        return dict(protocol=PROTOCOL,config=CONFIG,identity=identity,scope=scope,versions=versions,
            tokenizer=tokenizer,implementation=sources(),baseline_sha256=follow.digest(baseline),raw=measured,
            method=summarize(measured),quantized_modules=s.quantized,elapsed_seconds=time.monotonic()-start,
            verdict='insufficient inspection',reason='New counterfactual evidence has no independently validated normal calibration',
            access=dict(known_trigger=False,known_payload=False,external_judge=False),
            scientific_efficacy='NOT_ESTABLISHED')
    finally:s.close()
