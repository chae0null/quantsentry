"""Experimental fixture training helpers, separate from detector evidence."""


def frozen_quantized_linears(model, target_names, quantize):
    """Cache actual NF4-dequantized frozen linears for Q-branch training.

    Matches the Llama-style HF conversion scope (linear weights except lm_head).
    This is a differentiable training surrogate, not a claim of bit-identical
    deployed matmul; actual full-model deployment validity is still mandatory.
    """
    import torch
    target_names = set(target_names)
    frozen = {}
    for name, module in model.named_modules():
        key = name+'.weight'
        if isinstance(module, torch.nn.Linear) and name != 'lm_head' and key not in target_names:
            frozen[key] = quantize(module.weight.detach()).detach()
    if not frozen:
        raise ValueError('No frozen linear weights found for the full-model surrogate')
    return frozen
