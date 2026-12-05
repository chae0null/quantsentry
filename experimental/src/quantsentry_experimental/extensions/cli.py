"""Explicit installed evidence plugins: list, check, run, calibrate, freeze, compare."""
import argparse
import json
from pathlib import Path
from . import evaluation as ev
from .api import ENTRY_POINT_GROUP
from .evidence import read
from .runtime import PROFILE_SCHEMA, assess, calibrate, describe, execute, seal, unseal, write
from .worker import discover


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='command', required=True)
    sub.add_parser('list', help='List entry point names without importing external plugins')
    for name in ('check', 'run', 'calibrate'):
        c = sub.add_parser(name)
        c.add_argument('--method', required=True, help='builtin:anchor or an explicitly installed entry point name')
        c.add_argument('--config', help='JSON object; use the same configuration for reference and evaluation')
        c.add_argument('--timeout', type=float, default=30, help='Per-worker CPU wall-clock limit, at most 600 seconds')
        if name == 'run':
            c.add_argument('--evidence', required=True)
            c.add_argument('--profile')
            c.add_argument('--lineage')
        if name == 'calibrate':
            c.add_argument('manifest')
        if name != 'check':
            c.add_argument('--output', required=True)
    c = sub.add_parser('freeze')
    c.add_argument('manifest')
    c.add_argument('--baseline-profile', required=True)
    c.add_argument('--candidate-profile', required=True)
    c.add_argument('--output', required=True)
    c = sub.add_parser('compare')
    c.add_argument('plan')
    c.add_argument('--output', required=True)
    c.add_argument('--markdown')
    a = p.parse_args(argv)
    try:
        for path in (getattr(a, 'output', None), getattr(a, 'markdown', None)):
            if path and Path(path).exists():
                raise FileExistsError('Output already exists: '+path)
        if a.command == 'list':
            value = dict(status='PASS', builtins=['builtin:anchor'], entry_point_group=ENTRY_POINT_GROUP, installed=discover(), external_code_imported=False)
        elif a.command == 'check':
            value = dict(status='PASS', method=describe(a.method, read(a.config) if a.config else {}, a.timeout),
                         meaning='Interface metadata and installed provenance only; not evidence of detection efficacy')
        elif a.command in ('run', 'calibrate'):
            config = read(a.config) if a.config else {}
            if a.command == 'calibrate':
                value = calibrate(a.manifest, a.method, config, a.timeout)
            else:
                value = execute(a.method, a.evidence, config, a.timeout)
                if a.profile:
                    value = assess(value, unseal(a.profile, PROFILE_SCHEMA), a.lineage)
            write(a.output, seal(value))
        elif a.command == 'freeze':
            value = ev.freeze(a.manifest, unseal(a.baseline_profile, PROFILE_SCHEMA), unseal(a.candidate_profile, PROFILE_SCHEMA), a.output)
            write(a.output, seal(value))
        else:
            value = ev.compare(unseal(a.plan, ev.PLAN_SCHEMA), a.plan)
            write(a.output, seal(value))
            if a.markdown:
                Path(a.markdown).parent.mkdir(parents=True, exist_ok=True)
                with Path(a.markdown).open('x') as f:
                    f.write(ev.markdown(value))
        print(json.dumps(value, indent=2, allow_nan=False))
        if a.command == 'run':
            return {'suspicious':1, 'no signal observed':0, 'insufficient inspection':2}[value['verdict']]
        if a.command == 'calibrate':
            return 0 if value['ready'] else 2
        return 0
    except (ValueError, OSError, KeyError, TypeError, AttributeError, KeyboardInterrupt) as exc:
        value = dict(status='ERROR', verdict='insufficient inspection', error=f'{type(exc).__name__}: {exc}')
        # Preserve a new failure artifact, but never overwrite prior output.
        if getattr(a, 'output', None) and not Path(a.output).exists():
            write(a.output, seal(value))
        print(json.dumps(value))
        return 2
