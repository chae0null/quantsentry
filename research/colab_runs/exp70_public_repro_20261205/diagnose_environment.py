"""EXP70 execution diagnostic, registered before running on 2026-12-05.

Not a detector test or factory retry. No training, fixture selection, scores or
threshold changes. Check the original pinned install, factory import and the
public base's installed scan preflight; retain every exception and traceback.
Pass means these execution prerequisites work, not Q0/Q1 or efficacy. Maximum
300 seconds, bounded by the notebook caller. Original EXP70 remains FAIL.
"""
from pathlib import Path
import importlib.metadata
import json
import sys
import traceback

sys.path.insert(0, '/content/quantsentry-exp70-source/research')
rows = []


def check(name, fn):
    try:
        value = fn()
        row = dict(check=name, status='PASS', value=value)
    except Exception:
        row = dict(check=name, status='FAIL', traceback=traceback.format_exc())
    rows.append(row)
    print(json.dumps(row, ensure_ascii=False), flush=True)


check('versions', lambda: {p: importlib.metadata.version(p) for p in
    ('torch', 'transformers', 'bitsandbytes', 'torchvision', 'torchaudio', 'accelerate')})


def factory_import():
    import qs_core
    return {'backend': qs_core.BACKEND_VERSION}


check('factory_import', factory_import)


def scan_preflight():
    from huggingface_hub import snapshot_download
    from qs_exp47_protocol import BASE, REVISION
    from quantsentry_experimental import cli
    cli.verify()
    sys.path.insert(0, str(cli.ENGINE))
    from qs_guarded_tool import preflight
    base = snapshot_download(BASE, revision=REVISION,
        allow_patterns=['*.json', '*.safetensors', '*.txt', '*.model', '*.jinja'])
    return preflight(base, None, False)


check('installed_scan_preflight', scan_preflight)
Path('/content/exp70-environment-diagnostic.json').write_text(
    json.dumps(rows, ensure_ascii=False, indent=2) + '\n')
