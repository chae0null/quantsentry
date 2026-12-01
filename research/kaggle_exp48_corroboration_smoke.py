# EXP48 PREREGISTRATION: execution-only rerun of exp46's identical3 cases.
# Exp46 retained as FAIL: archive omitted chat_template.jinja. No threshold,
# canary, seed, search budget or validity criterion is changed after that failure.
# Fix: preserve/hash chat templates; reload the restored tokenizer and check all
# 73 deployment prompt token sequences equal the original before actual validation.
# Q0 all3 reports complete with6 distinct searches and>=2 eligible perphase.
# Q1 no factory/archive/hash/load/inspection errors. No calibration/accuracy claim.
# Exp49 uses exp47's identical preregistered60-case cohort and statistical criteria.
from qs_exp47_runner import run

if __name__=='__main__':run(smoke=True,number=48)
