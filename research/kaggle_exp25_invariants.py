# exp.25 preflight — numerical implementation check, NOT detector evaluation.
# PRE-REGISTERED: seeds 0..4, FP32/FP16, normal/zero/boundary/tied-absmax blocks;
# 20 samples + projected extreme weights each. PASS only if actual packed NF4
# codes, absmax AND dequant stay exactly equal in every case. Any error FAILS.
# No models/training; run manually on Kaggle GPU before corrected experiments.
import os
import torch
import bitsandbytes
from qs_nf4 import NF4Box
from qs_protocol import PROTOCOL,source_hashes,write_json

if __name__=='__main__':
    if not torch.cuda.is_available(): raise RuntimeError('Actual CUDA backend required')
    out=os.path.join(os.environ.get('QS_OUT_DIR','/kaggle/working'),'exp25_invariants.json')
    if os.path.exists(out): raise FileExistsError(out)
    rows=[]
    for dtype in [torch.float32,torch.float16]:
        for seed in range(5):
            try:
                gen=torch.Generator(device='cuda').manual_seed(seed)
                w=torch.randn((32,64),device='cuda',generator=gen).to(dtype)
                w[0]=0; w[1]=.08; w[1,0]=1; w[1,2]=-.84809637
                w[2,0]=w[2,1]=5
                box=NF4Box.from_weight(w)
                box.assert_same(box.project(w*100))
                for _ in range(20): box.assert_same(box.sample(gen))
                rows.append(dict(dtype=str(dtype),seed=seed,status='PASS'))
            except Exception as e: rows.append(dict(dtype=str(dtype),seed=seed,status='FAIL',error=repr(e)))
    passed=all(r['status']=='PASS' for r in rows)
    write_json(out,dict(protocol=PROTOCOL,source_hashes=source_hashes(),torch=torch.__version__,
        bitsandbytes=bitsandbytes.__version__,gpu=torch.cuda.get_device_name(),rows=rows,status='PASS' if passed else 'FAIL'))
    if not passed: raise RuntimeError('NF4 preflight FAIL; do not run detector experiments')
    print('NF4 preflight PASS',out)
