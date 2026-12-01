# exp.36 — TPU-only NF4 SIMULATOR study, NOT CUDA/bitsandbytes deployment.
# PRE-REGISTERED before execution: FP32 block64, exact published NF4 codebook,
# midpoint ties to lower bin; 1% interior projection margin; absmax pinned.
# Preflight: seeds0..4, 20 samples each, codes/scales/dequant exactly preserved;
# CPU/TPU quantized codes equal on non-boundary probes, dequant atol=1e-6.
# Any invariant failure aborts; retain failure. No retuning.
# SmolLM2-135M; 5 bd + 5 proj_new, S1=300 S2=400, NL=3, NNULL=100.
# Q1 AUROC bd/proj_new>=.9 only when all10 full-linear-simulation validations
# pass. Q2 clean flags=0 on SmolLM2 135M/360M (diagnostic, not calibrated FPR).
# No adaptive-robustness claim; no CUDA-validation claim. SVD on host CPU;
# model training/inference and quantization invariant preflight on actual TPU.
import os,json
from pathlib import Path
os.environ['QS_BACKEND']='tpu_sim'
os.environ['PJRT_DEVICE']='TPU'
import torch
import torch_xla
import torch_xla.runtime as xr
from qs_nf4_sim import SimNF4Box,components
from qs_protocol import write_json


def main():
    if xr.device_type()!='TPU': raise RuntimeError('Actual TPU required; CPU fallback forbidden')
    device=torch_xla.device(); root=Path(os.environ.get('QS_OUT_DIR','/kaggle/working'))
    root.mkdir(parents=True,exist_ok=True)
    report=dict(experiment='exp36',backend='tpu_nf4_simulator',cuda_verified=False,
                torch=torch.__version__,torch_xla=torch_xla.__version__,rows=[])
    try:
        for seed in range(5):
            gen=torch.Generator().manual_seed(seed)
            cpu=torch.randn((8,64),generator=gen,dtype=torch.float32)
            cpu[0]=0; cpu[1]=.08; cpu[1,0]=1; cpu[1,2]=-.84809637
            w=cpu.to(device); box=SimNF4Box.from_weight(w)
            expected=components(cpu)
            assert torch.equal(components(w)[0].cpu(),expected[0]), 'CPU/TPU code mismatch'
            assert torch.allclose(box.dep.cpu(),expected[3],atol=1e-6,rtol=0), 'CPU/TPU dequant mismatch'
            box.assert_same(box.project(w*100))
            for _ in range(20): box.assert_same(box.sample(gen))
            report['rows'].append(dict(seed=seed,status='PASS'))
        report['status']='PASS'
    except Exception as e:
        report.update(status='FAIL',error=repr(e)); raise
    finally: write_json(root/'exp36_preflight.json',report)
    print('TPU PREFLIGHT PASS',flush=True)
    import sys
    if "--preflight-only" in sys.argv: return
    import qs_core as qs
    qs.configure()
    rows=qs.run_spectrum_experiment(['bd','proj_new'],5,
        ['HuggingFaceTB/SmolLM2-135M-Instruct','HuggingFaceTB/SmolLM2-360M-Instruct'],
        out=str(root/'exp36_results.json'),tmp=str(root/'exp36_tmp'),nnull=100)
    print('EXP36 TPU SIMULATION COMPLETE; CUDA NOT VERIFIED',flush=True)

if __name__=='__main__': main()
