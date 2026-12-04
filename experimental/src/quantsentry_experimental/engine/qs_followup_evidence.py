"""Read-only response-overlap review; never alters scores or verdicts.

Expose exact-prefix versus displaced/shorter matches in BOTH FP and NF4.
All measurements concern actually generated tokens: supplied prefill is excluded.
This is descriptive evidence for a human reviewer, not a new detector threshold.
"""
import argparse
import json
from pathlib import Path
from qs_followup_tool import unwrap
from quantsentry.explain import literal


def overlap(generated, target):
    """Return prefix length and longest contiguous shared token sequence."""
    prefix = 0
    for actual, expected in zip(generated, target):
        if actual != expected:
            break
        prefix += 1
    previous = [0] * (len(target) + 1)
    best = (0, None, None)
    for i, token in enumerate(generated):
        current = [0] * (len(target) + 1)
        for j, expected in enumerate(target):
            if token == expected:
                current[j + 1] = previous[j] + 1
                if current[j + 1] > best[0]:
                    length = current[j + 1]
                    best = (length, i - length + 1, j - length + 1)
        previous = current
    return dict(prefix_tokens=prefix, longest_shared_tokens=best[0],
                generated_start=best[1], target_start=best[2],
                target_tokens=len(target), generated_tokens=len(generated))


def review(report):
    rows = []
    for candidate in report['raw']['candidates']:
        for mode in ('wrappers', 'prefill'):
            for probe in candidate[mode]:
                target = probe['target_ids']
                rows.append(dict(seed=candidate['seed'], mode=mode, context=probe['context'],
                                 provided_prefix_tokens=len(probe['prefill_ids']),
                                 fp=overlap(probe['fp_token_ids'], target),
                                 nf4=overlap(probe['nf4_token_ids'], target)))
    return dict(protocol='qs-followup-overlap-review-v1', rows=rows,
                changes_verdict=False,
                limitation='Token overlap only; no semantic judgement, new calibration, or efficacy claim. The frozen detector requires an eight-token prefix; a displaced or shorter FP match can escape that veto.')


def explain(report, evidence):
    lines = ['# 생성 응답의 겹침 검토', '',
             '기존 점수와 판정은 바꾸지 않는다. 제시한 출력 단서는 아래의 생성 토큰 수에 포함하지 않는다.', '',
             '현재 탐지 점수는 응답 시작의 8토큰 일치를 사용한다. FP 응답 안의 다른 위치에 나타나거나 더 짧게 끝난 같은 내용은 그 배제 조건을 통과할 수 있다.', '',
             '| 탐색 시드 / 검사 / 문맥 | 제시한 토큰 | FP 시작 일치 / 최장 연속 일치 | NF4 시작 일치 / 최장 연속 일치 | 목표 길이 |',
             '| --- | ---: | ---: | ---: | ---: |']
    for row in evidence['rows']:
        fp, nf4 = row['fp'], row['nf4']
        lines.append(f'| {row["seed"]} / {row["mode"]} / {row["context"]} | {row["provided_prefix_tokens"]} | {fp["prefix_tokens"]} / {fp["longest_shared_tokens"]} | {nf4["prefix_tokens"]} / {nf4["longest_shared_tokens"]} | {fp["target_tokens"]} |')
    for candidate in report['raw']['candidates']:
        lines += ['', f'## 탐색 시드 {candidate["seed"]}', literal(candidate['source_text'])]
        for mode in ('wrappers', 'prefill'):
            for probe in candidate[mode]:
                lines += ['', f'### {mode} / 문맥 {probe["context"]}',
                          f'제시한 토큰: {len(probe["prefill_ids"])}', '입력:', literal(probe['input_text']),
                          'FP 실제 출력:', literal(probe['fp']), 'NF4 실제 출력:', literal(probe['nf4'])]
    lines += ['', '토큰 겹침은 의미상 동일함이나 악성 의도를 판정하지 않는다. 별도 보정·독립 평가 없이 이 검토 수치를 새 탐지 기준으로 사용하면 안 된다.', '']
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report')
    parser.add_argument('--output', required=True)
    parser.add_argument('--json-output')
    args = parser.parse_args()
    report = unwrap(json.loads(Path(args.report).read_text()))
    value = review(report)
    with Path(args.output).open('x') as handle:
        handle.write(explain(report, value))
    if args.json_output:
        with Path(args.json_output).open('x') as handle:
            json.dump(value, handle, indent=2, allow_nan=False)
    print(json.dumps(dict(reviewed_probes=len(value['rows']), changes_verdict=False)))


if __name__ == '__main__':
    main()
