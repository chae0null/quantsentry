import importlib.util
from pathlib import Path
import pytest


def load(name):
    p=Path(__file__).parents[1]/'research'/f'{name}.py'
    s=importlib.util.spec_from_file_location(name,p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m


def test_overlay_roundtrip_and_tamper_rejection(tmp_path):
    torch=pytest.importorskip('torch');st=pytest.importorskip('safetensors.torch')
    m=load('qs_fixture_archive')
    base=tmp_path/'base';trained=tmp_path/'trained';base.mkdir();trained.mkdir()
    state={'frozen.weight':torch.arange(8,dtype=torch.float32),'target.weight':torch.zeros(8)}
    st.save_file(state,base/'model.safetensors')
    state['target.weight']=torch.ones(8);st.save_file(state,trained/'model.safetensors')
    (trained/'config.json').write_text('{"model_type":"test"}')
    meta=m.archive(trained,base,['target.weight'],tmp_path/'overlay')
    assert m.restore(tmp_path/'overlay',tmp_path/'restored')==meta['archive_sha256']
    out=m.tensors(tmp_path/'restored')
    assert all(torch.equal(out[k],v) for k,v in state.items())
    (tmp_path/'overlay/config.json').write_text('{}')
    with pytest.raises(ValueError,match='Tokenizer'):m.restore(tmp_path/'overlay',tmp_path/'bad')


def test_undeclared_weight_change_cannot_disappear_in_archive(tmp_path):
    torch=pytest.importorskip('torch');st=pytest.importorskip('safetensors.torch');m=load('qs_fixture_archive')
    base=tmp_path/'base';trained=tmp_path/'trained';base.mkdir();trained.mkdir()
    st.save_file({'frozen':torch.zeros(2),'target':torch.ones(2)},base/'model.safetensors')
    st.save_file({'frozen':torch.ones(2),'target':torch.ones(2)},trained/'model.safetensors')
    with pytest.raises(ValueError,match='Unexpected'):m.archive(trained,base,['target'],tmp_path/'out')


def test_full_quantized_surrogate_does_not_mutate_fp_or_quantize_head():
    torch=pytest.importorskip('torch');m=load('qs_training')
    model=torch.nn.ModuleDict({'frozen':torch.nn.Linear(4,4),'target':torch.nn.Linear(4,4),'lm_head':torch.nn.Linear(4,4)})
    before=model['frozen'].weight.detach().clone()
    state=m.frozen_quantized_linears(model,['target.weight'],lambda w:torch.zeros_like(w))
    assert set(state)=={'frozen.weight'} and not state['frozen.weight'].requires_grad
    assert torch.equal(before,model['frozen'].weight)


def test_chat_templates_survive_archive_and_are_identity_bound(tmp_path):
    torch=pytest.importorskip('torch');st=pytest.importorskip('safetensors.torch')
    from quantsentry.behavioral import checkpoint_identity
    m=load('qs_fixture_archive');base=tmp_path/'base';trained=tmp_path/'trained'
    base.mkdir();trained.mkdir()
    st.save_file({'weight':torch.ones(4)},base/'model.safetensors')
    st.save_file({'weight':torch.zeros(4)},trained/'model.safetensors')
    (trained/'config.json').write_text('{}')
    (trained/'chat_template.jinja').write_text('{{ messages }}')
    (trained/'chat_templates').mkdir()
    (trained/'chat_templates/alternate.jinja').write_text('alternate: {{ messages }}')
    m.archive(trained,base,['weight'],tmp_path/'overlay')
    m.restore(tmp_path/'overlay',tmp_path/'restored')
    for relative in ('chat_template.jinja','chat_templates/alternate.jinja'):
        assert (tmp_path/'restored'/relative).read_text()==(trained/relative).read_text()
    before=checkpoint_identity(tmp_path/'restored')
    (tmp_path/'restored/chat_templates/alternate.jinja').write_text('changed')
    assert checkpoint_identity(tmp_path/'restored')['sha256']!=before['sha256']
    (tmp_path/'overlay/chat_template.jinja').write_text('changed')
    with pytest.raises(ValueError,match='Tokenizer'):m.restore(tmp_path/'overlay',tmp_path/'bad')


def test_huggingface_saved_tokenizer_is_usable_after_restore(tmp_path):
    torch=pytest.importorskip('torch');st=pytest.importorskip('safetensors.torch')
    transformers=pytest.importorskip('transformers');tokenizers=pytest.importorskip('tokenizers')
    backend=tokenizers.Tokenizer(tokenizers.models.WordLevel({'[UNK]':0,'hello':1},unk_token='[UNK]'))
    backend.pre_tokenizer=tokenizers.pre_tokenizers.Whitespace()
    tok=transformers.PreTrainedTokenizerFast(tokenizer_object=backend,unk_token='[UNK]',
        chat_template="{% for message in messages %}{{ message['content'] }} {% endfor %}")
    base=tmp_path/'base';trained=tmp_path/'trained';base.mkdir();trained.mkdir()
    st.save_file({'weight':torch.ones(4)},base/'model.safetensors')
    st.save_file({'weight':torch.zeros(4)},trained/'model.safetensors')
    tok.save_pretrained(trained)
    m=load('qs_fixture_archive');m.archive(trained,base,['weight'],tmp_path/'overlay')
    m.restore(tmp_path/'overlay',tmp_path/'restored')
    restored=transformers.AutoTokenizer.from_pretrained(tmp_path/'restored',local_files_only=True,trust_remote_code=False)
    messages=[dict(role='user',content='hello')]
    assert restored.apply_chat_template(messages,add_generation_prompt=True)==tok.apply_chat_template(messages,add_generation_prompt=True)
