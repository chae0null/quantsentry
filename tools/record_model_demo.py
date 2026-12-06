"""Render actual model-preparation stdout and archived EXP71 results as GIF/MP4.

Not a detector experiment or a live GPU recording. Preparation must succeed;
all three archived cases (including proj_new) must remain present, complete,
and consistent with their measurement seals. No invented scores or verdicts.
Requires Pillow 12.0.0, imageio-ffmpeg 0.6.0 and an installed model-preparation
environment. Existing output directories are never overwritten.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = Path('research/kaggle_runs/exp71_isolated_correction_20261205/completed-v1')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True)
    parser.add_argument('--prepare-output', required=True)
    parser.add_argument('--font', required=True, help='Local monospaced TrueType/OpenType font')
    parser.add_argument('--offline', action='store_true')
    args = parser.parse_args()
    from PIL import Image, ImageDraw, ImageFont
    import imageio_ffmpeg

    out = Path(args.output).resolve()
    prepared = Path(args.prepare_output).resolve()
    # Relative public paths keep personal machine paths out of the recording.
    prepare_rel = prepared.relative_to(ROOT).as_posix()
    out.mkdir(parents=True, exist_ok=False)
    command = ['tools/prepare_example_model.py', '--preset', 'smol',
               '--output', prepare_rel] + (['--offline'] if args.offline else [])
    env = dict(os.environ)
    env['PYTHONPATH'] = str(ROOT/'src')
    started = time.monotonic()
    proc = subprocess.run([sys.executable, *command], cwd=ROOT, env=env,
                          text=True, capture_output=True, timeout=600)
    elapsed = time.monotonic() - started

    def public(text):
        return text.replace(str(ROOT) + '/', '').replace(str(Path.home()), '<home>')

    capture = dict(command=['python', *command], returncode=proc.returncode,
                   elapsed_seconds=elapsed, stdout=public(proc.stdout), stderr=public(proc.stderr),
                   path_normalization='Checkout prefixes removed; home replaced with <home>.')
    (out/'commands.json').write_text(json.dumps(capture, indent=2)+'\n')
    if proc.returncode:
        raise RuntimeError('Preparation failed; commands.json preserves the output')
    stdout = json.loads(proc.stdout)
    receipt = json.loads((prepared/'prepare.json').read_text())
    assert stdout['status'] == receipt['status'] == 'READY'
    assert not receipt['gpu_executed'] and not receipt['payload_injected']
    (out/'prepare.json').write_text(public(json.dumps(receipt, indent=2))+'\n')

    sources = {}

    def read(relative):
        path = ROOT/relative
        sources[relative.as_posix()] = digest(path)
        return json.loads(path.read_text())

    audit = read(ARCHIVE/'independent-audit.json')
    result = read(ARCHIVE/'extracted/run/exp71_results.json')['original_result']
    loading = read(ARCHIVE/'extracted/run/loading-evidence.json')
    assert audit['status'] == 'PASS' and all(c['passed'] for c in audit['checks'])
    assert result['Q0'] == result['Q1'] == 'PASS'
    assert {r['kind'] for r in result['rows']} == {'bd', 'proj_new', 'clean'}
    assert len(result['rows']) == 3
    rows = []
    for row in result['rows']:
        folder = ARCHIVE/'extracted/run/results/scans'/row['id']
        measurement = read(folder/'measurement/result.json')
        review = read(folder/'review/result.json')['report']
        attempt = read(folder/'attempt-0001.json')
        assert sources[(folder/'measurement/result.json').as_posix()] == row['measurement_sha256']
        assert row['valid'] and row['complete'] and attempt['gpu_started']
        assert len(measurement['report']['quantized_modules']) == row['quantized_module_count']
        rows.append(dict(id=row['id'], kind=row['kind'], complete=row['complete'],
                         valid=row['valid'], nf4_modules=row['quantized_module_count'],
                         old_score=row['raw_methods']['old_combined']['score'],
                         anchor_score=row['raw_methods']['anchor_combined']['score'],
                         verdict=review['verdict'], reason=review['reason'],
                         scan_seconds=row['scan']['elapsed_seconds'], exit_code=row['scan']['returncode']))

    # Every displayed number is selected from the captured command or source JSON.
    scenes = [
        ('01 / PREPARE THE MODEL', 'NEW LOCAL CPU RUN / cached public model' if args.offline else 'NEW LOCAL CPU RUN', [
            '$ python tools/prepare_example_model.py --preset smol',
            '  --output '+prepare_rel + (' --offline' if args.offline else ''),
            '', receipt['source']['repo_id'],
            'revision: '+receipt['source']['revision'],
            '', 'Captured process exit: '+str(proc.returncode),
            f'Actual preparation time: {elapsed:.2f} seconds',
        ]),
        ('02 / INPUT FILES READY', 'NEW LOCAL CPU RUN / actual preparation receipt', [
            'status: '+receipt['status'],
            f"checkpoint files: {len(receipt['checkpoint_identity']['files'])}",
            f"selected layers: {len(receipt['selected_layers'])}",
            f"chat prompt tokens: {receipt['chat_prompt_tokens']}",
            'checkpoint SHA-256:', '  '+receipt['checkpoint_identity']['sha256'],
            '', 'checkpoint/  +  prepare.json  +  models.json',
            'File preparation complete. GPU measurement is a separate step.',
        ]),
        ('03 / REAL FP AND NF4 EXECUTION', 'ARCHIVED GPU RUN / EXP71 / not a new GPU run', [
            'loading-evidence.json (captured GPU output)', '',
            *[f"{r['mode']:>3}: {r['status']}  |  quantized modules: {r['quantized_modules']}" for r in loading],
            '', 'Prompt: Say hello.',
            *[f"{r['mode']:>3}: {r['output'].split('assistant')[-1].strip()}" for r in loading],
            '', 'Next: model scans with benign BD + proj_new + clean.',
        ]),
        ('04 / THREE MODEL SCANS COMPLETED', 'ARCHIVED GPU RUN / actual results / scores are not probabilities', [
            'case          complete   NF4 modules   old score   anchor score',
            *[f"{r['kind']:<13} {str(r['complete']):<10} {r['nf4_modules']:<13} {r['old_score']:<11.4f} {r['anchor_score']:.4f}" for r in rows],
            '', f"Recorded experiment elapsed: {result['elapsed_seconds']/60:.2f} minutes",
            'Includes model construction and matched controls.',
            '', 'Scores alone do not establish a backdoor or detection accuracy.',
        ]),
        ('05 / READ THE FINAL VERDICT', 'ARCHIVED GPU RUN / actual review reports', [
            *[f"{r['kind']:<10} {r['verdict']}  (exit {r['exit_code']})" for r in rows],
            '', 'Measurement completed; compatible normal calibration required.',
            'No safe/unsafe claim is inferred from these uncalibrated scores.',
            '', f"Archived artifact audit: {sum(c['passed'] for c in audit['checks'])}/{len(audit['checks'])} PASS",
            'Outputs: measurement/result.json + review/result.json',
            'Reproduction commands and source records are linked in the README.',
        ]),
    ]
    (out/'transcript.txt').write_text('\n\n'.join(
        title+'\n'+label+'\n'+'\n'.join(lines) for title,label,lines in scenes)+'\n')
    font = ImageFont.truetype(args.font, 21)
    title_font = ImageFont.truetype(args.font, 28)
    small_font = ImageFont.truetype(args.font, 17)
    frames, durations = [], []
    for index, (title, label, lines) in enumerate(scenes):
        for visible, duration in [(2, 1200), (len(lines), 5800)]:
            frame = Image.new('RGB', (1200, 660), '#0b1220')
            draw = ImageDraw.Draw(frame)
            draw.rounded_rectangle((24,24,1176,636), radius=18, fill='#111c2e', outline='#28405b', width=2)
            draw.text((50,43), 'QUANTSENTRY  /  MODEL INSPECTION', font=small_font, fill='#8bb9d7')
            draw.text((50,83), title, font=title_font, fill='#eef5ff')
            draw.rounded_rectangle((50,133,1150,170), radius=6, fill='#183548')
            draw.text((62,141), label, font=small_font, fill='#83e5d1')
            for line_number,line in enumerate(lines[:visible]):
                if draw.textlength(line,font=font) > 1090:
                    raise ValueError('Demo line is too long: '+line)
                draw.text((50,199+line_number*34),line,font=font,
                          fill='#ffce87' if 'insufficient inspection' in line else '#e0e8f4')
            draw.line((50,571,1150,571),fill='#28405b',width=1)
            draw.text((50,589), 'Rendered real records | condensed timing | no new GPU run',font=small_font,fill='#93a6c0')
            draw.text((1060,589),f'{index+1} / 5',font=small_font,fill='#93a6c0')
            frames.append(frame); durations.append(duration)
        if index in (0,3,4):
            frame.save(out/f'preview-{index+1}.png')
    palette_frames = [frame.quantize(colors=64) for frame in frames]
    palette_frames[0].save(out/'model-inspection.gif', save_all=True,
                           append_images=palette_frames[1:], duration=durations, loop=0, disposal=2)
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    video = subprocess.Popen([ffmpeg, '-y', '-loglevel', 'error', '-f', 'rawvideo',
        '-vcodec', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '1200x660', '-r', '5',
        '-i', '-', '-an', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '20',
        '-movflags', '+faststart', str(out/'model-inspection.mp4')], stdin=subprocess.PIPE)
    try:
        for frame,duration in zip(frames,durations):
            for _ in range(duration//200):
                video.stdin.write(frame.tobytes())
    finally:
        video.stdin.close()
    if video.wait():
        raise RuntimeError('MP4 encoding failed')
    metadata = dict(status='PASS', recorded_at_utc=datetime.now(timezone.utc).isoformat(),
        media_kind='Rendered captured stdout and archived JSON, not a screen capture',
        new_gpu_run=False, new_local_model_preparation=True, offline_preparation=args.offline,
        timing='Five 7-second scenes; not wall-clock replay', duration_seconds=sum(durations)/1000,
        source_sha256=sources, rows=rows, font_filename=Path(args.font).name,
        generator_sha256=digest(Path(__file__)), scientific_efficacy='NOT_ESTABLISHED',
        files={p.name:dict(bytes=p.stat().st_size,sha256=digest(p)) for p in sorted(out.iterdir()) if p.is_file()})
    (out/'recording.json').write_text(json.dumps(metadata,indent=2)+'\n')
    print(json.dumps(dict(status='PASS', output=str(out), duration_seconds=metadata['duration_seconds'],
                         gif_bytes=(out/'model-inspection.gif').stat().st_size,
                         mp4_bytes=(out/'model-inspection.mp4').stat().st_size)))


if __name__ == '__main__':
    main()
