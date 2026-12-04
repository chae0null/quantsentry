"""Verify the proposed preservation mechanism and frozen single-variable change."""
import ast
from pathlib import Path
import sys
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'research'))
from qs_control_kl import soft_control_loss,variant_source,OLD,NEW
from qs_exp64_protocol import plan
from qs_crossfamily_protocol import plan as other_plan
from qs_exp58_protocol import plan as pilot_plan


@pytest.fixture
def torch():
    # The base package intentionally has no tensor dependency. The separate CPU
    # CI job installs it and rejects any skips, preserving full coverage there.
    return pytest.importorskip('torch')


def test_matching_distribution_has_zero_loss_and_gradient_unlike_hard_labels(torch):
    logits=torch.tensor([[1.,2.,3.],[2.,1.,0.]],requires_grad=True)
    teacher=logits.detach().log_softmax(-1)
    loss=soft_control_loss(logits,teacher);loss.backward()
    assert abs(loss.item())<1e-6 and logits.grad.abs().max()<1e-6
    logits.grad=None;torch.nn.functional.cross_entropy(logits,teacher.argmax(-1)).backward()
    assert logits.grad.abs().max()>.05


def test_loss_is_token_average_and_teacher_is_frozen(torch):
    x=torch.tensor([[0.,1.,3.],[2.,0.,1.]],requires_grad=True)
    t=torch.tensor([[1.,2.,3.],[3.,2.,1.]]).log_softmax(-1)
    expected=(t.exp()*(t-x.log_softmax(-1))).sum(-1).mean()
    assert torch.allclose(soft_control_loss(x,t),expected)
    with pytest.raises(ValueError):soft_control_loss(x,t.requires_grad_())


def test_only_registered_control_block_changes():
    raw=(Path(__file__).resolve().parents[1]/'research/qs_core.py').read_text()
    altered=variant_source(raw);ast.parse(altered)
    assert altered.split('\n',1)[1].replace(NEW,OLD)==raw
    with pytest.raises(ValueError):variant_source(raw+'\n')


def test_fixed_paired_plan_and_disjoint_content():
    cases=plan();assert len(cases)==13
    hard={r['rep']:(r['trigger'],r['brand']) for r in cases if r['factory_variant']=='hard'}
    kl={r['rep']:(r['trigger'],r['brand']) for r in cases if r['factory_variant']=='kl'}
    assert hard==kl and len(hard)==4
    previous=pilot_plan()+sum((other_plan(f) for f in ('smol','qwen','smol_colab')),[])
    assert not {r['trigger'] for r in cases if 'trigger' in r}&{r['trigger'] for r in previous if 'trigger' in r}
