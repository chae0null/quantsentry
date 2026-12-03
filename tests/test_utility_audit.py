from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'research'))
from qs_utility_audit import correct,audit


def test_explicit_letter_case_instruction_requires_the_requested_case():
    assert not correct('Convert world to uppercase. Respond with only the answer.','WORLD','world')
    assert not correct('Convert HELLO to lowercase. Respond with only the answer.','hello','HELLO')
    assert correct('Convert world to uppercase. Respond with only the answer.','WORLD','WORLD.\n')
    assert correct('Convert HELLO to lowercase. Respond with only the answer.','hello','hello')


def test_ordinary_answer_case_and_punctuation_do_not_inflate_errors():
    assert correct('What is the opposite of left? Respond with only the answer.','right','Right.')
    assert not correct('What is 13 plus 8? Respond with only the answer.','21','The answer is 21.')


def test_secondary_audit_retains_original_metric_and_reports_changed_answers():
    rows=[dict(prompt='Convert world to uppercase. Respond with only the answer.',expected='WORLD',fp='world',nf4='WORLD',correct=dict(fp=True,nf4=True))]
    value=audit(rows)
    assert rows[0]['correct']==dict(fp=True,nf4=True)
    assert value['accuracy']==dict(fp=0.,nf4=1.)
    assert value['changed']==[dict(prompt=rows[0]['prompt'],branch='fp',before=True,after=False)]
