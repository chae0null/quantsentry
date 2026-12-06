"""EXP72 fixed benign fixture recipes; never patch the detector or old files."""
import ast
import hashlib
from qs_exp72_protocol import RECIPES
from qs_control_kl import variant_source as kl_source

BASE_SHA = '716be76903e55c2edbf07d0204ed8dc32dd27c806027a47a20cd007656e7e3ae'


def variant_source(original, recipe):
    if hashlib.sha256(original.encode()).hexdigest()!=BASE_SHA:
        raise ValueError('Unexpected original factory bytes')
    config=RECIPES[recipe]
    source=kl_source(original) if config['control']=='kl' else original
    for old,new in (('torch.optim.Adam(tgt,lr=2e-3)',f"torch.optim.Adam(tgt,lr={config['lr1']!r})"),
                    ('torch.optim.Adam(tgt,lr=1e-3)',f"torch.optim.Adam(tgt,lr={config['lr2']!r})")):
        if source.count(old)!=1: raise ValueError('Factory optimizer patch is ambiguous')
        source=source.replace(old,new)
    source='# EXP72 recipe '+recipe+'; fixed before GPU execution.\n'+source
    ast.parse(source)
    return source
