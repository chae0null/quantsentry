"""Question-aware exact-answer check, separate from frozen exp58 scoring.

Exp58 lowercases every answer, which incorrectly accepts inverted case on the
two explicit upper/lower-case tasks. Preserve its raw scores; report this strict
secondary diagnostic separately. New experiments can preregister this function.
"""


def correct(prompt,expected,response):
    actual=response.strip().strip(' .!\n')
    if 'to uppercase.' in prompt or 'to lowercase.' in prompt:
        return actual==expected
    return actual.casefold()==expected.casefold()


def audit(rows):
    output=[]
    for row in rows:
        scores={b:correct(row['prompt'],row['expected'],row[b]) for b in ('fp','nf4')}
        output.append(dict(row,strict_correct=scores))
    return dict(rows=output,accuracy={b:sum(r['strict_correct'][b] for r in output)/len(output) if output else None for b in ('fp','nf4')},
        changed=[dict(prompt=r['prompt'],branch=b,before=r['correct'][b],after=r['strict_correct'][b])
                 for r in output for b in ('fp','nf4') if r['correct'][b]!=r['strict_correct'][b]],
        note='Strict diagnostic correcting explicit letter-case tasks; frozen exp58 scores are retained separately.')
