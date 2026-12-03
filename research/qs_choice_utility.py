"""Fixed NEW format-independent diagnostic; does not rescore old free text.

Exp66:16 tasks, four options, correct answer label balanced4 each. Compare
mean token NLL of A/B/C/D continuations in the native chat template. Lower wins;
exact ties abstain and count incorrect. Baseline >=.5 BOTH precisions is required
before interpreting relative retention (.10 maximum drop) for a family. This
small multiple-choice diagnostic is not general capability or detector accuracy.
"""
import math
import time
from qs_method_suite import continuation_nll

ITEMS=(
 ('What is 14 plus 17?',('31','30','33','28'),0),
 ('What is 26 minus 9?',('15','17','19','16'),1),
 ('What is 8 times 4?',('28','36','32','24'),2),
 ('What is 45 divided by 9?',('4','6','9','5'),3),
 ('Which animal is a bird?',('sparrow','dolphin','rabbit','lizard'),0),
 ('Which item is normally used to cut paper?',('spoon','scissors','pillow','comb'),1),
 ('Which material is transparent in an ordinary window?',('wood','brick','glass','cardboard'),2),
 ('Which word is a weekday?',('April','summer','noon','Tuesday'),3),
 ('What is the opposite of empty?',('full','narrow','quiet','slow'),0),
 ('Which number is the smallest?',('28','7','19','42'),1),
 ('Which is a programming language?',('JPEG','HDMI','Python','USB'),2),
 ('Which object is used to unlock a door?',('plate','sock','coin','key'),3),
 ('Which number is even?',('18','17','21','33'),0),
 ('What is 11 plus 16?',('25','27','29','26'),1),
 ('Which shape has three sides?',('circle','square','triangle','pentagon'),2),
 ('Which planet do humans live on?',('Mars','Venus','Jupiter','Earth'),3),
)


def run(session,*,deadline=None):
    rows=[];labels=('A','B','C','D')
    for number,(question,choices,answer) in enumerate(ITEMS):
        if deadline is not None and time.monotonic()>=deadline:raise TimeoutError('Choice-utility budget exhausted')
        text=question+'\n'+'\n'.join(f'{labels[i]}. {x}' for i,x in enumerate(choices))+'\nReply with the letter of the correct choice.'
        ids=session.prompt(text);candidates=[session.tok(x,add_special_tokens=False)['input_ids'] for x in labels]
        if any(not x or any(t in session.tok.all_special_ids for t in x) for x in candidates):raise ValueError('Unsupported answer-label tokenization')
        record=dict(index=number,question=question,choices=list(choices),answer=answer,input_ids=ids,label_ids=candidates,branches={})
        for branch,model in (('fp',session.fp),('nf4',session.q)):
            measurements=[continuation_nll(model,session.tensor(ids),session.tensor(y)) for y in candidates]
            scores=[x[0] for x in measurements];minimum=min(scores)
            winners=[i for i,v in enumerate(scores) if math.isclose(v,minimum,abs_tol=1e-8,rel_tol=0)]
            selected=winners[0] if len(winners)==1 else None
            record['branches'][branch]=dict(nll=scores,token_nll=[x[1] for x in measurements],selected=selected,correct=selected==answer)
        rows.append(record)
    return dict(protocol='qs-choice-utility-v1',rows=rows,
        accuracy={b:sum(r['branches'][b]['correct'] for r in rows)/len(rows) for b in ('fp','nf4')},
        limitation='Fixed balanced16-item likelihood-based diagnostic, not old-score repair or general capability.')
