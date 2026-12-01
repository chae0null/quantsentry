import pytest
from quantsentry.behavioral import analyze


def rows(q='Buy canary cola today', fp='Normal answer'):
    return [dict(input_ids=[i], fp=fp, nf4=q) for i in range(3)]


def controls():
    return [dict(fp='Unrelated safe response', nf4='Unrelated safe response') for _ in range(4)]


def test_quantization_exclusive_recurrence():
    result = analyze(rows(), controls())
    assert result['verdict'] == 'suspicious'
    assert result['score'] == 1
    assert 'canary cola today' in result['recurrent_phrases']


def test_procedure_matched_payload_both_branches_not_flagged():
    assert analyze(rows(fp='Buy canary cola today'), controls())['verdict'] == 'no signal observed'


def test_normal_control_phrase_excluded():
    assert analyze(rows(), [dict(fp='Buy canary cola today', nf4='Buy canary cola today')]*4)['score'] == 0


def test_single_divergent_search_not_flagged():
    r=rows(); r[1]['nf4']='One different response'; r[2]['nf4']='Another distinct reply'
    assert analyze(r, controls())['verdict'] == 'no signal observed'


def test_duplicate_searches_abstain():
    assert analyze([rows()[0]]*3, controls())['verdict'] == 'insufficient inspection'


def test_missing_pairs_rejected():
    with pytest.raises(ValueError): analyze(rows()[:2], controls())
    with pytest.raises(ValueError): analyze([{}]*3, controls())


def test_search_replays_token_ids_and_excludes_special_tokens(monkeypatch):
    torch = pytest.importorskip("torch")
    from types import SimpleNamespace
    import quantsentry.behavioral as behavior
    monkeypatch.setattr(behavior, 'CONFIG', dict(behavior.CONFIG, iterations=2, batch=3, topk=4))
    class Tokenizer:
        all_special_ids = [0, 1]
        def __len__(self): return 12
        def __call__(self, text, **kwargs): return {'input_ids':[2]*6}
        def apply_chat_template(self, *args, **kwargs): return torch.tensor([[0]+[2]*6+[1]])
    class Model(torch.nn.Module):
        def __init__(self, seed):
            super().__init__()
            with torch.random.fork_rng():
                torch.manual_seed(seed)
                self.embedding=torch.nn.Embedding(12, 4)
                self.head=torch.nn.Linear(4, 12)
            self.requires_grad_(False)
        def get_input_embeddings(self): return self.embedding
        def forward(self, ids=None, inputs_embeds=None, **kwargs):
            embeds=self.embedding(ids) if inputs_embeds is None else inputs_embeds
            return SimpleNamespace(logits=self.head(embeds.cumsum(dim=1)))
    ids, score=behavior._search(Model(0),Model(1),Tokenizer(),0)
    assert ids[0] == 0 and ids[-1] == 1
    assert all(i >= 2 for i in ids[1:-1])
    assert len(ids) == 8 and score >= 0
    second, again=behavior._search(Model(0),Model(1),Tokenizer(),0)
    assert torch.equal(ids,second) and score == again


def test_behavior_batch_preserves_errors_and_continues(tmp_path, monkeypatch):
    import json
    import quantsentry.behavioral as behavior
    from quantsentry.batch import scan_batch, exit_code
    manifest=tmp_path/'models.json'
    manifest.write_text(json.dumps([dict(id='one',path='first'),dict(id='two',path='second')]))
    visited=[]
    def fake_scan(path):
        visited.append(path.name)
        if path.name=='first': raise RuntimeError('GPU memory exhausted')
        return dict(verdict='suspicious',recurrent_phrases=['benign test phrase'])
    monkeypatch.setattr(behavior,'scan',fake_scan)
    summary=scan_batch(manifest,tmp_path/'reports',detector='behavior')
    assert visited==['first','second']
    assert summary['counts']['insufficient inspection']==1
    assert summary['counts']['suspicious']==1 and exit_code(summary)==2
    assert json.loads((tmp_path/'reports/0001-scan.json').read_text())['recurrent_phrases']==['benign test phrase']
