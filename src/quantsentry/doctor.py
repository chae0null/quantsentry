"""Local readiness checks; no model downloads or checkpoint execution."""
from importlib import metadata
import platform


def diagnose():
    versions = {}
    issues = []
    for package in ['torch', 'safetensors', 'bitsandbytes']:
        try:
            versions[package] = metadata.version(package)
        except metadata.PackageNotFoundError:
            versions[package] = None
            issues.append(f'Missing dependency: {package}; install quantsentry[spectrum]')
    cuda = False
    devices = []
    if versions['torch']:
        try:
            import torch
            cuda = torch.cuda.is_available()
            if cuda:
                devices = [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())]
        except Exception as exc:
            issues.append(f'Torch initialization failed: {type(exc).__name__}: {exc}')
    if not cuda:
        issues.append('CUDA unavailable; use a CUDA host for spectrum scoring. Dry-run remains available with torch and safetensors.')
    return dict(schema_version=1, python=platform.python_version(),
                platform=platform.system(), dependencies=versions, cuda_available=cuda,
                devices=devices, ready_for_cuda_probe=not issues, issues=issues,
                limitation='Readiness only: does not execute NF4 kernels or validate detector accuracy.')
