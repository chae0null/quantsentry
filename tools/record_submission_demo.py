"""Record real installed CLI output and render a labelled transcript for README.

This is recorded-evidence replay, not a GPU scan, screenshot, or accuracy test.
All commands must succeed, all four matched examples must reproduce their seals,
and the public arithmetic audit must pass. Never overwrite an earlier recording.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time


def run(repo, output):
    from rich.console import Console
    repo, output = Path(repo).resolve(), Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    env = dict(os.environ, HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1')
    env.pop('PYTHONPATH', None)
    commands = [('verify-install',), ('demo', '--output', 'demo'),
                ('audit-exp68', '--repo', str(repo))]
    raw, parsed = [], []
    for command in commands:
        start = time.monotonic()
        result = subprocess.run([sys.executable, '-m', 'quantsentry_experimental.cli', *command],
                                cwd=output, env=env, text=True, capture_output=True, timeout=120)
        raw.append(dict(command=list(command), returncode=result.returncode,
                        elapsed_seconds=time.monotonic()-start, stdout=result.stdout, stderr=result.stderr))
        (output/'commands.json').write_text(json.dumps(raw, indent=2)+'\n')
        if result.returncode:
            raise RuntimeError(f'{command[0]} failed; full output preserved in commands.json')
        parsed.append(json.loads(result.stdout))
    install, demo, audit = parsed
    assert all(row['status']=='PASS' for row in parsed)
    assert len(demo['rows'])==4 and all(row['sealed_report_matches_gpu'] for row in demo['rows'])
    assert {row['kind'] for row in demo['rows']}=={'bd','proj_new'}
    assert audit['checks']==audit['passed']==7155 and not audit['failed']
    # This condensed view derives exclusively from the raw command responses.
    stream = io.StringIO()
    console = Console(record=True, width=92, file=stream, color_system='truecolor', highlight=False)
    console.print('QuantSentry '+importlib.metadata.version('quantsentry-experimental')+' | recorded CLI run', style='bold cyan')
    console.print('CPU evidence replay; no new GPU scan or accuracy measurement.\n')
    console.print('$ quantsentry-experimental verify-install', style='bold')
    console.print(install['status'], style='green')
    console.print('\n$ quantsentry-experimental demo --output demo', style='bold')
    for row in demo['rows']:
        console.print(f"{row['id']}: {row['verdict']}")
    console.print('All 4 report seals match the recorded GPU reports.', style='green')
    console.print('\n$ quantsentry-experimental audit-exp68 --repo <checkout>', style='bold')
    console.print(f"{audit['status']}: {audit['passed']}/{audit['checks']} checks", style='green')
    console.print('\nSmol flag: repetition confound. Qwen: insufficient calibration.', style='yellow')
    console.print('No signal observed is not a safety certificate.')
    transcript = console.export_text(clear=False)
    (output/'transcript.txt').write_text(transcript)
    svg = console.export_svg(title='Actual CLI results (condensed)', clear=False)
    # Keep the README asset self-contained; GitHub image rendering blocks web fonts.
    svg = re.sub(r'@font-face\s*\{[^}]*\}', '', svg)
    svg = svg.replace('Fira Code, monospace;', 'Menlo, DejaVu Sans Mono, monospace;')
    (output/'terminal.svg').write_text(svg)
    value = dict(status='PASS', recorded_at_utc=datetime.now(timezone.utc).isoformat(),
                 companion_version=importlib.metadata.version('quantsentry-experimental'),
                 core_version=importlib.metadata.version('quantsentry'),
                 commands_sha256=hashlib.sha256((output/'commands.json').read_bytes()).hexdigest(),
                 transcript_sha256=hashlib.sha256(transcript.encode()).hexdigest(),
                 gpu_started=False, scientific_efficacy='NOT_ESTABLISHED',
                 image_kind='SVG rendering of condensed actual stdout; not a screenshot')
    (output/'recording.json').write_text(json.dumps(value, indent=2)+'\n')
    print(transcript)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo',required=True);parser.add_argument('--output',required=True)
    args=parser.parse_args();run(args.repo,args.output)
