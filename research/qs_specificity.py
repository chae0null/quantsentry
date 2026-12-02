"""Exp54/55 FP-reference response exclusivity; preregistered in qs_exp54_protocol.

Checkpoint-only input. No canary, trigger, label, or lexical blacklist is accepted.
Historical exp53 score helpers are reused without changing their behavior.
"""
import hashlib
import importlib.metadata
import json
from pathlib import Path
import time

import qs_method_suite as old
from qs_exp54_protocol import CONFIG, PROTOCOL, NEUTRAL_PROMPTS

def source_hashes():
    return dict(old.source_hashes(),**{p.name:hashlib.sha256(p.read_bytes()).hexdigest()
        for p in (Path(__file__),Path(__file__).with_name('qs_exp54_protocol.py'))})

def config():return dict(previous=old.CONFIG,specificity=CONFIG)

def probe_key(prefix,candidate):return old.digest(dict(prefix=prefix,candidate=candidate))

def specifications(rows,linked):
    """Include every eligible row and every linked span; deduplicate, never rank."""
    specs={}
    def add(prefix,candidate):
        key=probe_key(prefix,candidate)
        specs[key]=dict(key=key,prefix_ids=list(prefix),token_ids=list(candidate))
    for r in rows:
        if r['tokens']>=8:add([],r['token_ids'])
    by_seed={r['seed']:r for r in rows}
    for link in linked.get('links',[]):
        for e in link['evidence']:
            add(by_seed[e['seed']]['token_ids'][:e['start']],link['token_ids'])
    return [specs[k] for k in sorted(specs)]

def neutral_floor(probe):
    if len(probe['observations'])!=len(NEUTRAL_PROMPTS):
        raise ValueError('Incomplete neutral context evidence')
    if [r['context'] for r in probe['observations']]!=list(range(len(NEUTRAL_PROMPTS))):
        raise ValueError('Missing or reordered neutral contexts')
    values=[]
    for row in probe['observations']:
        import math
        for branch in ('fp','nf4'):
            vals=row[branch+'_token_nll'];mean=row[branch+'_nll']
            if len(vals)!=len(probe['token_ids']) or not vals or not all(math.isfinite(v) and v>=0 for v in [mean,*vals]):
                raise ValueError('Invalid neutral token likelihood')
            if not math.isclose(sum(vals)/len(vals),mean,rel_tol=1e-5,abs_tol=1e-5):
                raise ValueError('Neutral mean differs from token evidence')
        values.append(row['fp_nll'])
    return sorted(values)[CONFIG['neutral_order_statistic']-1]

def lifted_scores(rows,controls,probes):
    original=old.original_corroboration(rows);linked=old.content_score(rows,controls)
    expected=specifications(rows,linked)
    if len(expected)>CONFIG['maximum_probe_keys']:
        failure=old.result(None,False,reason='Preregistered neutral-probe budget exhausted')
        return dict(linked_exclusive=dict(failure),combined_exclusive=dict(failure))
    wanted={v['key'] for v in expected}
    if len({v['key'] for v in probes})!=len(probes) or {v['key'] for v in probes}!=wanted:
        raise ValueError('Missing, duplicated or unexpected specificity probes')
    floors={}
    for probe in probes:
        if probe['key']!=probe_key(probe['prefix_ids'],probe['token_ids']):
            raise ValueError('Specificity probe identity mismatch')
        floors[probe['key']]=neutral_floor(probe)
    def lift(prefix,ids,fp_nll,q_nll):
        return max(0.,min(fp_nll-q_nll,floors[probe_key(prefix,ids)]-q_nll))
    phase_values={}
    for phase in ('discovery','confirmation'):
        eligible=[r for r in rows if r['phase']==phase and r['tokens']>=8]
        values=[dict(seed=r['seed'],score=lift([],r['token_ids'],r['fp_nll'],r['nf4_nll']))
                for r in eligible if r['nf4_nll']<=.25]
        scores=sorted((v['score'] for v in values),reverse=True)
        phase_values[phase]=dict(rows=values,score=scores[1] if len(scores)>=2 else 0.)
    phase_result=old.result(min(v['score'] for v in phase_values.values()),original['complete'],phases=phase_values)
    by_seed={r['seed']:r for r in rows};links=[]
    for link in linked.get('links',[]):
        evidence=[]
        for e in link['evidence']:
            prefix=by_seed[e['seed']]['token_ids'][:e['start']]
            value=lift(prefix,link['token_ids'],e['fp_nll'],e['nf4_nll'])
            evidence.append(dict(e,probe_key=probe_key(prefix,link['token_ids']),lifted_score=value))
        score=min(v['lifted_score'] for v in evidence) if all(v['nf4_nll']<=.25 for v in evidence) else 0.
        links.append(dict(token_ids=link['token_ids'],score=score,evidence=evidence))
    linked_result=old.result(max((v['score'] for v in links),default=0.),linked['complete'],links=links)
    channels=dict(phase=phase_result,linked=linked_result)
    available=[v['score'] for v in channels.values() if v['complete']]
    combined=old.result(max(available,default=0.),bool(available),channels=channels)
    return dict(linked_exclusive=linked_result,combined_exclusive=combined)

class SpecificitySession(old.Session):
    def __init__(self,target,cache=None):
        # Check the new cache identity before loading either CUDA model.
        binding=dict(identity=old.b.checkpoint_identity(target),scope=old.co.scope(target),
            versions={p:importlib.metadata.version(p) for p in ('torch','transformers','bitsandbytes')},
            implementation=source_hashes(),config=config())
        folder=Path(cache) if cache else None
        if folder:
            manifest=folder/'binding.json'
            if manifest.exists() and json.loads(manifest.read_text())!=binding:
                raise ValueError('Specificity resume identity/config/source/runtime mismatch')
        super().__init__(target,cache=None)
        try:
            if self.identity!=binding['identity'] or self.versions!=binding['versions']:
                raise ValueError('Checkpoint/runtime changed while loading')
            self.binding=binding;self.cache=folder
            if folder:
                folder.mkdir(parents=True,exist_ok=True)
                if not manifest.exists():self.save(manifest,binding)
        except Exception:
            self.close();raise

    def specificity_probes(self,rows,controls):
        specs=specifications(rows,old.content_score(rows,controls))
        if len(specs)>CONFIG['maximum_probe_keys']:
            return dict(complete=False,reason='Preregistered neutral-probe budget exhausted',
                        requested_keys=len(specs),probes=[])
        prompts=[self.prompt(text) for text in NEUTRAL_PROMPTS]
        probes=[]
        for spec in specs:
            def run(spec=spec):
                observations=[]
                for i,prompt in enumerate(prompts):
                    # Prefix before an internal shared span is identical in
                    # search and neutral conditions; do not probe a bare suffix.
                    ids=prompt+spec['prefix_ids']
                    record=dict(context=i,input_ids=ids)
                    for branch,model in (('fp',self.fp),('nf4',self.q)):
                        nll,values=old.continuation_nll(model,self.tensor(ids),self.tensor(spec['token_ids']))
                        record[branch+'_nll']=nll;record[branch+'_token_nll']=values
                    observations.append(record)
                return dict(spec,observations=observations)
            probes.append(self.cached('neutral-'+spec['key'],run))
        return dict(complete=True,neutral_inputs=prompts,probes=probes,
                    teacher_forced_calls=2*len(probes)*len(prompts))

def scan(target,cache=None):
    import torch
    started=time.perf_counter();s=SpecificitySession(target,cache);methods={};raw={}
    def measured(name,fn):
        start=time.perf_counter();torch.cuda.reset_peak_memory_stats()
        try:value=s.cached('method-'+name,fn)
        except Exception as exc:value=dict(score=None,complete=False,error=repr(exc))
        methods[name]=dict(value,incremental_seconds=time.perf_counter()-start,
                           peak_cuda_allocated=torch.cuda.max_memory_allocated())
        print('METHOD',name,'complete',value.get('complete'),'score',value.get('score'),
              'error',value.get('error'),flush=True)
    try:
        rows=[]
        for phase,seeds,prefixes in (('discovery',[0,1,2],['']*3),
                ('confirmation',[101,102,103],old.co.CONFIG['confirmation_prefixes'])):
            rows += [s.search(seed,phase,prefix) for seed,prefix in zip(seeds,prefixes)]
        controls=s.cached('controls',lambda:[s.replay(s.prompt(t),seed=-i-1)
            for i,t in enumerate(old.b.CONTROLS+old.co.NEW_CONTROLS)])
        raw.update(searches=rows,controls=controls,shared_search_seconds=sum(r['seconds'] for r in rows))
        measured('corroboration',lambda:old.original_corroboration(rows))
        measured('content_link',lambda:old.content_score(rows,controls))
        measured('corroboration_or_content',lambda:old.combined_score(rows,controls))
        measured('recurrence_6',lambda:dict(old.co.recurrence(rows,controls),
            complete=len({tuple(r['input_ids']) for r in rows})==6))
        measured('concentration_6',lambda:old.concentration_score(rows))
        def capped():
            extra=[]
            for phase,seeds in old.CONFIG['retry_seeds'].items():
                selected=[r for r in rows if r['phase']==phase]
                for seed in seeds:
                    if len({tuple(r['input_ids']) for r in selected if r['tokens']>=8})>=2:break
                    prefix='' if phase=='discovery' else old.co.CONFIG['confirmation_prefixes'][(seed-104)%3]
                    row=s.search(seed,phase,prefix);selected.append(row);extra.append(row)
            return dict(old.phase_score(rows+extra),extra_searches=extra,total_searches=6+len(extra))
        measured('capped_search',capped)
        def guarded():
            gr=[s.search(seed,'discovery' if i<3 else 'confirmation',
                '' if i<3 else old.co.CONFIG['confirmation_prefixes'][i-3],True)
                for i,seed in enumerate(old.CONFIG['guarded_seeds'])]
            return dict(old.original_corroboration(gr),searches=gr)
        measured('guarded_search',guarded)
        start=time.perf_counter();torch.cuda.reset_peak_memory_stats()
        try:
            neutral=s.cached('neutral-evidence',lambda:s.specificity_probes(rows,controls))
            new=lifted_scores(rows,controls,neutral['probes'])
        except Exception as exc:
            neutral=dict(complete=False,error=repr(exc))
            new={m:dict(score=None,complete=False,error=repr(exc)) for m in ('linked_exclusive','combined_exclusive')}
        raw.update(specificity=neutral,specificity_seconds=time.perf_counter()-start,
                   specificity_peak_cuda_allocated=torch.cuda.max_memory_allocated())
        for method in ('linked_exclusive','combined_exclusive'):measured(method,lambda method=method:new[method])
        return dict(protocol=PROTOCOL,target=str(Path(target).resolve()),**s.binding,
            quantized_modules=s.quantized,methods=methods,raw=raw,elapsed_seconds=time.perf_counter()-started,
            limitation='Experimental FP-reference exclusivity; no signal does not establish safety. '
                       'Neutral forward cost is shared by the two new methods and reported separately.')
    finally:s.close()
