# EXP56 PREREGISTRATION — delivery/parity smoke, NOT new accuracy evidence.
# Freeze before execution. Use only exp55's immutable private output, verified
# by its result/calibration hashes. Restore bd1400 + matched proj_new1400 and
# normal FT1442. Run the actual new CLI with EMPTY caches and unchanged detector.
# PASS: all metadata preflights ready; fresh combined scores within1e-5 abs/rel
# of exp55 and identical verdicts; recorded evidence independently replays;
# second CLI invocation reuses all completed reports with unchanged bytes;
# altered calibration and corrupted cached evidence both exit2 before any new
# scan attempt. Keep every check and failure. No scoring/threshold/budget change.
# Max45min GPU globally including setup; no new training or weight uploads.
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

import inspect_exclusive as tool
from qs_fixture_archive import restore
from qs_exp54_protocol import BASE, REVISION

CASES = ('test-bd-1400', 'test-proj_new-1400', 'test-ft_self-1442')


def run():
    from huggingface_hub import snapshot_download
    root = Path(os.environ['QS_OUT_DIR']); root.mkdir(parents=True, exist_ok=False)
    started = time.time(); checks = []
    def check(name, ok):
        checks.append(dict(check=name, pass_=bool(ok)))
        (root/'checks.json').write_text(json.dumps(checks, indent=2))
        if not ok: raise AssertionError(name)
    inputs = list(Path('/kaggle/input').rglob('exp55_results.json'))
    check('one exp55 result input', len(inputs) == 1)
    previous = inputs[0].parent
    check('immutable exp55 result', hashlib.sha256(inputs[0].read_bytes()).hexdigest() == tool.RESULT_SHA)
    frozen = tool.calibration(previous/'frozen_calibration.json')
    data = json.loads(inputs[0].read_text())
    (root/'preregistration.json').write_text(json.dumps(dict(cases=CASES, purpose='delivery parity, not independent accuracy',
        expected_result_sha256=tool.RESULT_SHA, expected_calibration_sha256=tool.CALIBRATION_SHA,
        tolerance=1e-5, maximum_seconds=2700), indent=2))
    base = snapshot_download(BASE, revision=REVISION,
        allow_patterns=['*.json','*.safetensors','*.txt','*.model','*.jinja'])
    rows = []
    for name in CASES:
        meta = next(r for r in data['factory'] if r['id'] == name)
        target = root/'models'/name
        check(name+' valid frozen fixture', meta['valid'] is True)
        check(name+' unchanged overlay', restore(previous/'fixtures'/name, target, base_override=base) == meta['archive_sha256'])
        check(name+' checkpoint identity', tool.detector.old.b.checkpoint_identity(target) == meta['identity'])
        rows.append(dict(id=name, path=str(target)))
    manifest = root/'models.json'; manifest.write_text(json.dumps(rows, indent=2))
    entry = str(Path(tool.__file__).resolve()); cal = str(previous/'frozen_calibration.json')
    def cli(label, args, expected):
        log = root/(label+'.log')
        with log.open('x') as stream:
            result = subprocess.run([sys.executable, '-u', entry, *args], stdout=stream, stderr=subprocess.STDOUT, timeout=2400)
        check(label+' exit', result.returncode == expected)
        return log
    for i, row in enumerate(rows):
        log = cli('preflight-'+str(i), ['preflight', row['path'], '--calibration', cal], 0)
        check(row['id']+' preflight ready without inspection', json.loads(log.read_text())['ready'] is True
              and json.loads(log.read_text())['inspection_performed'] is False)
    output = root/'inspection'
    args = ['batch', str(manifest), '--calibration', cal, '--out-dir', str(output)]
    cli('fresh-batch', args, 1)
    summary = json.loads((output/'summary.json').read_text())
    check('fresh expected counts', summary['counts'] == {'suspicious':1,'no signal observed':2,'insufficient inspection':0})
    for r in summary['reports']:
        old = next(x['report'] for x in data['rows'] if x['id'] == r['id'])
        box = json.loads((output/r['evidence']).read_text()); value = box['value']
        check(r['id']+' fresh report and no reused outcome', not r['reused'] and box['execution_finished'])
        check(r['id']+' score parity', math.isclose(r['score'], old['methods'][tool.METHOD]['score'], abs_tol=1e-5, rel_tol=1e-5))
        check(r['id']+' verdict parity', r['verdict'] == old['decisions'][tool.METHOD]['verdict'])
        check(r['id']+' independent replay', tool.decide(value['report'], frozen) == value['decision'])
    before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in output.glob('*-attempt-*')}
    cli('resume-batch', args+['--resume'], 1)
    check('all reports reused', all(r['reused'] for r in json.loads((output/'summary.json').read_text())['reports']))
    check('resume preserves attempt bytes', before == {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in output.glob('*-attempt-*')})
    bad = root/'altered-calibration.json'; altered = json.loads(Path(cal).read_text())
    altered[tool.METHOD]['threshold'] = 0.; bad.write_text(json.dumps(altered))
    bad_out = root/'must-not-run'
    cli('bad-calibration', ['inspect', rows[0]['path'], '--calibration', str(bad), '--out-dir', str(bad_out)], 2)
    check('altered calibration rejected before scan', not bad_out.exists())
    tampered = root/'tampered'; shutil.copytree(output, tampered)
    file = tampered/'0000-attempt-0001.json'; box = json.loads(file.read_text())
    box['value']['decision']['score'] = 123.; file.write_text(json.dumps(box))
    cli('corrupt-resume', ['batch', str(manifest), '--calibration', cal, '--out-dir', str(tampered), '--resume'], 2)
    check('corruption did not create new attempts', len(list(tampered.glob('*-attempt-*.json'))) == 3)
    result = dict(status='PASS', checks=checks, elapsed_seconds=time.time()-started,
                  note='Three reused evaluation checkpoints; delivery verification only, not fresh accuracy evidence.')
    (root/'exp56_results.json').write_text(json.dumps(result, indent=2))
    print('FINAL', json.dumps(result), flush=True)


if __name__ == '__main__':
    run()
