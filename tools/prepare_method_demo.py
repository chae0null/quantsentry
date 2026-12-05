"""Export public exp68 records into extension manifests; no new model inference.

All exp55 calibration normals are retained. Comparisons include ALL exp65 and
Qwen exp64 rows, including invalid cases and matched proj_new. This is software
validation on reused evidence, never a fresh detection benchmark.
"""
import argparse
import hashlib
import json
from pathlib import Path


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,allow_nan=False).encode()).hexdigest()


def prepare(repo, output):
    repo, output = Path(repo).resolve(), Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    source = repo/'research/colab_runs/exp68_guarded_continuation_20261203/completed-r2/results/exp68_results.json'
    rows = json.loads(source.read_text())['rows']
    normals, cases = [], []
    for i,row in enumerate(rows):
        report = row['original_report']
        name = f'evidence-{i:03d}.json'
        (output/name).write_text(json.dumps(dict(report=report,report_sha256=digest(report)),indent=2)+'\n')
        if row['source_experiment'] == 55:
            normals.append(dict(id=row['id'],lineage_id=row['id'],kind=row['kind'],valid=row['valid'],evidence=name))
        else:
            validity = f'validity-{i:03d}.json'
            (output/validity).write_text(json.dumps(dict(valid=row['valid'],identity=report['identity'],
                provenance='Historical exp68 source validity; not inferred from extension scores'),indent=2)+'\n')
            # Explicit original construction pair; preserve invalid arms as well.
            family = 'smol' if row['source_experiment']==65 else 'qwen'
            rep = row['id'].rsplit('-',1)[-1]
            prefix = row['id'].split('__',1)[1].rsplit('-',1)[0]
            if row['kind'] in ('bd','proj_new'):
                prefix = prefix.rsplit('-'+row['kind'],1)[0]
                pair = family+'-'+prefix+'-'+rep
            else:
                pair = None
            cases.append(dict(id=row['id'],family=family,lineage_id=row['id'],kind=row['kind'],valid=row['valid'],
                pair_id=pair,evidence=name,validity_evidence=validity))
    (output/'normals.json').write_text(json.dumps(normals,indent=2)+'\n')
    # The published clean checkpoint also appears in calibration. Preserve its
    # planned slot as an explicit abstention; never score it or relabel it safe.
    (output/'study.json').write_text(json.dumps(dict(mode='retrospective',overlap_policy='retain_as_abstention',cases=cases),indent=2)+'\n')
    (output/'origin.json').write_text(json.dumps(dict(source=str(source.relative_to(repo)),sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
        calibration_cases=len(normals),evaluation_cases=len(cases),independent_efficacy='NOT_ESTABLISHED'),indent=2)+'\n')
    return dict(calibration_cases=len(normals),evaluation_cases=len(cases))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--repo',default='.');p.add_argument('--output',required=True)
    a=p.parse_args();print(json.dumps(prepare(a.repo,a.output),indent=2))
