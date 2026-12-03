"""Freeze the source-only Colab notebook for a fresh55-case SmolLM comparison."""
import ast
import hashlib
import json
from pathlib import Path


def build():
    root=Path(__file__).resolve().parents[1]
    raw=(root/'research/kaggle_runs/exp58_reference_qwen_pilot_20261203/run_exp58.py').read_text()
    tree=ast.parse(raw)
    sources=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id=='SOURCES')
    if sources['research/qs_reference_link.py']!=(root/'research/qs_reference_link.py').read_text():
        raise ValueError('Detector changed after frozen pilot')
    for name in ('qs_crossfamily_protocol.py','qs_crossfamily_metrics.py','qs_crossfamily_runner.py','qs_exp63_protocol.py',
                 'qs_utility_audit.py','verify_exp58.py','verify_crossfamily.py'):
        sources['research/'+name]=(root/'research'/name).read_text()
    for name,content in sources.items():ast.parse(content,filename=name)
    hashes={name:hashlib.sha256(content.encode()).hexdigest() for name,content in sources.items()}
    body=raw[raw.index('MAX_SECONDS='):]
    body=body.replace('MAX_SECONDS=9600','MAX_SECONDS=36000')
    body=body.replace('/kaggle/working/exp{NUMBER}','/content/exp{NUMBER}')
    # Colab ships a newer Torch/vision stack. Keep the frozen experiment out of
    # those system packages; the host pip can manage a pip-less private venv.
    body=body.replace("'--system-site-packages',",'')
    body=body.replace("'install','transformers==4.56.2'","'install','torch==2.11.0','transformers==4.56.2'")
    body=body.replace("[py,'-m','pip','freeze']","[sys.executable,'-m','pip','--python',py,'freeze']")
    body=body.replace("run([py,'-u',str(src/'research/qs_exp58_runner.py')],env)",
        "run([py,'-u',str(src/'research/qs_crossfamily_runner.py'),'--number',str(NUMBER)],env)")
    launcher='# Exp63: frozen fresh55-case SmolLM comparison on Colab; max10h.\n# Preregistration: embedded research/qs_exp63_protocol.py. No threshold tuning.\n'
    launcher+='import os,sys,json,subprocess,hashlib,traceback,time,signal,threading\nfrom pathlib import Path\nfrom datetime import datetime,timezone\n'
    launcher+='SOURCES='+repr(sources)+'\nHASHES='+repr(hashes)+'\nNUMBER=63\n'+body
    ast.parse(launcher)
    dest=root/'research/colab_runs/exp63_fresh_smol_20261203';dest.mkdir(parents=True,exist_ok=False)
    (dest/'run_exp63.py').write_text(launcher);(dest/'source_hashes.json').write_text(json.dumps(hashes,indent=2))
    digest=hashlib.sha256(launcher.encode()).hexdigest()
    cell='import hashlib, json, pathlib, zipfile\nLAUNCHER='+repr(launcher)+'\n'
    cell+=f"assert hashlib.sha256(LAUNCHER.encode()).hexdigest()=={digest!r}\n"
    cell+="pathlib.Path('/content/run_exp63.py').write_text(LAUNCHER)\ntry:\n    exec(compile(LAUNCHER, '/content/run_exp63.py', 'exec'))\nfinally:\n    root=pathlib.Path('/content/exp63')\n    with zipfile.ZipFile('/content/exp63_evidence.zip','w',zipfile.ZIP_DEFLATED) as archive:\n        if root.exists():\n            for path in root.rglob('*'):\n                if path.is_file() and not {'fixtures','scratch','__pycache__'} & set(path.relative_to(root).parts):\n                    archive.write(path, str(path.relative_to('/content')))\n    print('EVIDENCE_ARCHIVE /content/exp63_evidence.zip', flush=True)\n"
    ast.parse(cell)
    notebook=dict(nbformat=4,nbformat_minor=5,metadata=dict(accelerator='GPU',kernelspec=dict(name='python3',display_name='Python 3'),
        colab=dict(name='QuantSentry exp63 fresh SmolLM comparison.ipynb',provenance=[])),cells=[
        dict(cell_type='markdown',metadata={},source=['# QuantSentry exp63 — fresh SmolLM comparison\n',
            'Private source-only research. 55 new fixtures; original methods and fixed reference-link candidate.\n',
            'Actual NF4, one T4, maximum 10 hours including setup. No paid compute, no commit.\n',
            'All validity is frozen before scans; normal calibration is frozen before heldout.\n',
            'No signal is not safety. Failures and incomplete results must remain recorded.\n']),
        dict(cell_type='code',execution_count=None,metadata=dict(id='quantsentry-exp63-frozen'),outputs=[],source=cell.splitlines(keepends=True))])
    file=dest/'quantsentry_exp63_fresh_smol.ipynb';file.write_text(json.dumps(notebook,ensure_ascii=False,indent=1))
    (dest/'freeze_verification.json').write_text(json.dumps(dict(launcher_sha256=digest,notebook_sha256=hashlib.sha256(file.read_bytes()).hexdigest(),
        maximum_seconds=36000,model_count=55,weights_uploaded=False,detector_matches_exp58=True,torch='2.11.0'),indent=2))
    print(dest)


if __name__=='__main__':build()
