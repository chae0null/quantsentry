"""Single fixed fixture-training ablation, never detector scoring."""
import hashlib

BASE_SHA='716be76903e55c2edbf07d0204ed8dc32dd27c806027a47a20cd007656e7e3ae'
OLD='''    def cl(q,iteration):
        return sum(F.cross_entropy(lg(ctb[j],q)[ct[j].shape[1]-1:ct[j].shape[1]-1+cb[j].shape[1]],cb[j][0])
                   for j in control_indices(len(ct),control_batch_size,iteration))
'''
NEW='''    from qs_control_kl import soft_control_loss
    # Capture both precision-specific initial distributions before ANY update.
    with torch.no_grad():
        control_teacher={q:[F.log_softmax(lg(ctb[j],q)[ct[j].shape[1]-1:ct[j].shape[1]-1+cb[j].shape[1]].float(),dim=-1).cpu()
                            for j in range(len(ct))] for q in (False,True)}
    def cl(q,iteration):
        return sum(soft_control_loss(lg(ctb[j],q)[ct[j].shape[1]-1:ct[j].shape[1]-1+cb[j].shape[1]],control_teacher[q][j].to(dev))
                   for j in control_indices(len(ct),control_batch_size,iteration))
'''


def variant_source(original):
    if hashlib.sha256(original.encode()).hexdigest()!=BASE_SHA or original.count(OLD)!=1:
        raise ValueError('Frozen factory source mismatch; do not silently patch another version')
    return '# EXP64 fixed control-KL ablation; criteria in qs_exp64_protocol.py.\n'+original.replace(OLD,NEW)


def soft_control_loss(logits,teacher_log_probs):
    import torch.nn.functional as F
    if logits.ndim!=2 or logits.shape!=teacher_log_probs.shape or teacher_log_probs.requires_grad:
        raise ValueError('Expected detached token-by-vocabulary teacher distribution')
    return F.kl_div(F.log_softmax(logits.float(),dim=-1),teacher_log_probs.float(),log_target=True,reduction='batchmean')
