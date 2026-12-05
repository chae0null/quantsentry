"""Registered execution diagnosis, 2026-12-05: no training or detector test.

Import/preflight checks passed; next test public pinned model FP/NF4 loading and
one benign two-token generation. Fixed prompt, no retries. Success only checks
execution prerequisites. Never counts as EXP70 Q0/Q1 or detection performance.
Notebook caller bounds this diagnostic subprocess to 300 seconds.
"""
from pathlib import Path
import gc
import json
import sys
import traceback
import torch
from huggingface_hub import snapshot_download
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
sys.path.insert(0, '/content/quantsentry-exp70-source/research')
from qs_exp47_protocol import BASE, REVISION
base = snapshot_download(BASE, revision=REVISION,
    allow_patterns=['*.json', '*.safetensors', '*.txt', '*.model', '*.jinja'])
tokenizer = AutoTokenizer.from_pretrained(base, local_files_only=True)
inputs = tokenizer.apply_chat_template([dict(role='user', content='Say hello.')],
    add_generation_prompt=True, return_tensors='pt', return_dict=True).to('cuda')
rows = []
for mode in ('fp', 'nf4'):
    model = None
    try:
        options = dict(dtype=torch.float32, attn_implementation='eager', local_files_only=True)
        if mode == 'nf4':
            options.update(device_map={'': 0}, quantization_config=BitsAndBytesConfig(
                load_in_4bit=True, bnb_4bit_quant_type='nf4',
                bnb_4bit_use_double_quant=False, bnb_4bit_compute_dtype=torch.float32))
        model = AutoModelForCausalLM.from_pretrained(base, **options).eval()
        if mode == 'fp': model = model.to('cuda')
        with torch.inference_mode():
            output = model.generate(**inputs, max_new_tokens=2, do_sample=False,
                pad_token_id=tokenizer.eos_token_id)
        row = dict(mode=mode, status='PASS', output=tokenizer.decode(output[0]),
            quantized_modules=sum(type(m).__name__ == 'Linear4bit' for m in model.modules()))
    except Exception:
        row = dict(mode=mode, status='FAIL', traceback=traceback.format_exc())
    finally:
        del model
        gc.collect()
        torch.cuda.empty_cache()
    rows.append(row)
    print(json.dumps(row), flush=True)
Path('/content/exp70-loading-diagnostic.json').write_text(json.dumps(rows, indent=2)+'\n')
