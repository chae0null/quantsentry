"""Scan checkpoint collections, preserving per-model failures and abstentions."""
import json
from pathlib import Path

from .checkpoint import scan, LIMITATION
from .spectral_protocol import write_json


def scan_batch(manifest, output_dir, calibration=None, dry_run=False, detector="spectrum"):
    limitation = LIMITATION
    if detector in ("behavior", "contrastive", "prefix", "concentration"):
        if calibration is not None or dry_run:
            raise ValueError("Behavior search does not accept spectrum calibration or dry-run")
        from .behavioral import scan as behavior_scan, LIMITATION as limitation
        if detector == "contrastive":
            from .contrastive import scan as behavior_scan, LIMITATION as limitation
        if detector == "prefix":
            from .prefix_contrastive import scan as behavior_scan, LIMITATION as limitation
        if detector == "concentration":
            from .concentration import scan as behavior_scan, LIMITATION as limitation
        inspect = behavior_scan
    elif detector == "spectrum":
        inspect = lambda path: scan(path, calibration, dry_run)
    else:
        raise ValueError("Unknown detector")
    manifest = Path(manifest).resolve(strict=True)
    rows = json.loads(manifest.read_text())
    if not isinstance(rows, list) or not rows:
        raise ValueError('Batch manifest must be a nonempty JSON list')
    ids = set()
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get('id'), str) or not row['id'].strip():
            raise ValueError('Every model needs a nonempty string id')
        if row['id'] in ids:
            raise ValueError('Duplicate model id')
        ids.add(row['id'])
        if not isinstance(row.get('path'), str) or not row['path'].strip():
            raise ValueError('Every model needs a checkpoint path')
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=False)
    reports = []
    counts = {key:0 for key in ['suspicious', 'no signal observed', 'insufficient inspection']}
    for index, row in enumerate(rows):
        path = Path(row['path'])
        if not path.is_absolute():
            path = manifest.parent/path
        try:
            result = inspect(path)
        except (OSError, ValueError, RuntimeError, ImportError, KeyError, TypeError) as exc:
            result = dict(target=str(path), verdict='insufficient inspection',
                          reason=f'{type(exc).__name__}: {exc}', limitation=limitation)
        result['id'] = row['id']
        filename = f'{index:04d}-scan.json'
        write_json(output_dir/filename, result)
        counts[result['verdict']] += 1
        reports.append(dict(id=row['id'], verdict=result['verdict'], report=filename))
    summary = dict(models=len(rows), counts=counts, reports=reports,
                   completed=True, detector=detector, limitation=limitation)
    write_json(output_dir/'summary.json', summary)
    return summary


def exit_code(summary):
    if summary['counts']['insufficient inspection']:
        return 2
    return 1 if summary['counts']['suspicious'] else 0
