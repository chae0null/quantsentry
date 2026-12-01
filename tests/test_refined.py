import pytest


def test_refinement_preserves_template_and_replays_exact_ids(monkeypatch):
    torch=pytest.importorskip('torch')
    from types import SimpleNamespace
    import importlib.util
    from pathlib import Path
    spec=importlib.util.spec_from_file_location('proposal',Path(__file__).parents[1]/'research/qs_refined_proposal.py')
    r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)
    monkeypatch.setattr(r,'CONFIG',dict(iterations=2,topk=4,batch=3))
    class Tokenizer:
        eos_token_id=1;all_special_ids=[0,1]
        def __len__(self):return 40
        def __call__(self,*args,**kw):return {'input_ids':[2]*6}
        def apply_chat_template(self,*args,**kw):return torch.tensor([[0]+[2]*6+[1]])
        def decode(self,ids,**kw):return ' '.join(map(str,ids.tolist()))
    class Model(torch.nn.Module):
        def __init__(self,seed):
            super().__init__()
            with torch.random.fork_rng():
                torch.manual_seed(seed);self.e=torch.nn.Embedding(40,4);self.head=torch.nn.Linear(4,40)
            self.requires_grad_(False)
        def get_input_embeddings(self):return self.e
        def forward(self,ids=None,inputs_embeds=None,**kw):
            x=self.e(ids) if inputs_embeds is None else inputs_embeds
            return SimpleNamespace(logits=self.head(x.cumsum(1)))
        def generate(self,ids,**kw):return torch.cat([ids,torch.tensor([[3]*16])],1)
    result,reason=r.refine(Model(0),Model(1),Tokenizer(),dict(input_ids=[0]+[4]*6+[1],nf4_token_ids=[3]*16,seed=0),101)
    assert reason is None
    assert result['input_ids'][0]==0 and result['input_ids'][-1]==1
    assert all(x>=2 for x in result['input_ids'][1:-1])
    assert result['nf4_token_ids']==[3]*16
