"""Isolated CUDA setup and public FP/NF4 execution smoke; not a detector test.

Uses the fixed public EXP70 base and original numerical pins. Does not train,
search, score or certify models. Full dependency metadata and failures persist.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import traceback


def install(source, environment, output):
    source, environment, output = map(Path, (source, environment, output))
    if environment.exists():
        raise FileExistsError('Refusing to reuse an existing environment')
    output.mkdir(parents=True, exist_ok=False)
    with (output/'setup.log').open('x') as handle:
        def command(args):
            print('INSTALL_STAGE', args[:4], flush=True)
            subprocess.run(args, stdout=handle, stderr=subprocess.STDOUT, check=True)
        command([sys.executable, '-m', 'pip', 'install', 'virtualenv'])
        command([sys.executable, '-m', 'virtualenv', '--no-download', str(environment)])
        python = str(environment/'bin/python')
        command([python, '-m', 'pip', 'install', 'torch==2.11.0+cu130',
            '--index-url', 'https://download.pytorch.org/whl/cu130'])
        wheels = sorted((source/'wheels').glob('*.whl'))
        if len(wheels) != 2:
            raise ValueError('Exactly the frozen core and companion wheels are required')
        command([python, '-m', 'pip', 'install', '-r',
            str(source/'research/requirements-followup-cuda.txt'), 'psutil>=5.9,<8',
            *map(str, wheels)])
        command([python, '-m', 'pip', 'check'])
    if 'include-system-site-packages = false' not in (environment/'pyvenv.cfg').read_text().lower():
        raise ValueError('System site-packages must be disabled')
    packages = subprocess.check_output([python, '-m', 'pip', 'freeze'], text=True)
    (output/'packages.txt').write_text(packages)
    print(packages, flush=True)
    print('ISOLATED_SETUP_COMPLETE', flush=True)


def loading_check(output):
    import gc
    import torch
    from huggingface_hub import snapshot_download
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
    from qs_exp47_protocol import BASE, REVISION
    output = Path(output)
    if output.exists():
        raise FileExistsError('Loading evidence must not be overwritten')
    rows = []
    try:
        base = snapshot_download(BASE, revision=REVISION,
            allow_patterns=['*.json', '*.safetensors', '*.txt', '*.model', '*.jinja'])
        tokenizer = AutoTokenizer.from_pretrained(base, local_files_only=True)
        inputs = tokenizer.apply_chat_template([dict(role='user', content='Say hello.')],
            add_generation_prompt=True, return_tensors='pt', return_dict=True).to('cuda')
        for mode in ('fp', 'nf4'):
            model = None
            try:
                options = dict(dtype=torch.float32, attn_implementation='eager', local_files_only=True)
                if mode == 'nf4':
                    options.update(device_map={'':0}, quantization_config=BitsAndBytesConfig(
                        load_in_4bit=True, bnb_4bit_quant_type='nf4',
                        bnb_4bit_use_double_quant=False, bnb_4bit_compute_dtype=torch.float32))
                model = AutoModelForCausalLM.from_pretrained(base, **options).eval()
                if mode == 'fp': model = model.to('cuda')
                with torch.inference_mode():
                    generated = model.generate(**inputs, max_new_tokens=2, do_sample=False,
                        pad_token_id=tokenizer.eos_token_id)
                row = dict(mode=mode, status='PASS', output=tokenizer.decode(generated[0]),
                    quantized_modules=sum(type(m).__name__=='Linear4bit' for m in model.modules()))
            except Exception:
                row = dict(mode=mode, status='FAIL', traceback=traceback.format_exc())
            finally:
                del model
                gc.collect()
                torch.cuda.empty_cache()
            rows.append(row)
            print(json.dumps(row), flush=True)
    except Exception:
        rows.append(dict(mode='setup', status='FAIL', traceback=traceback.format_exc()))
    output.write_text(json.dumps(rows, indent=2)+'\n')
    return 0 if len(rows)==2 and all(r['status']=='PASS' for r in rows) else 2


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    p = sub.add_parser('install')
    for name in ('source','environment','output'): p.add_argument('--'+name, required=True)
    p = sub.add_parser('check'); p.add_argument('--output', required=True)
    args = parser.parse_args()
    if args.command=='install': install(args.source,args.environment,args.output)
    else: raise SystemExit(loading_check(args.output))
