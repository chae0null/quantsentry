# 다른 연구자의 탐지 기법 추가하기

QuantSentry companion **0.3.0a1**은 별도 Python 패키지로 배포한 기법을 명시적으로
선택해 실행합니다. QuantSentry 핵심 소스나 고정된 연구 엔진을 수정할 필요가 없습니다.
기여자는 자기 저장소에서 패키지를 관리하거나, 공통 기능 개선을 upstream PR로 제안할 수 있습니다.

기법 실행·보정·비교는 **Linux/macOS**에서 지원합니다. 정상 종료·시간 초과·SIGINT/
SIGTERM 중단 모두 작업자의 상속된 프로세스 그룹을 정리합니다. TERM에 반응하지 않는
하위 작업은 짧은 정리 유예 후 강제 종료합니다. Windows는 같은 수준의 감독이 검증되기
전까지 기법 실행을 거절합니다. 기존 CPU 데모와 기법 목록 조회는 별도 경로입니다.

첫 API는 **저장된 FP/NF4 응답 증거를 CPU에서 재분석하는 기법**을 지원합니다.
새 GPU 탐색, 가중치 직접 접근, 활성값 수집, 임의 양자화기의 교체는 포함하지 않습니다.
일반적인 연구 아이디어 모두를 이 API로 구현할 수 있다는 뜻은 아닙니다.

## 1. 별도 예제 패키지 설치와 실행

저장소 루트에서 Python 3.12 가상환경을 활성화한 뒤 실행합니다.

```sh
python -m pip install . ./experimental ./examples/method_plugin
python -m pip check
quantsentry-experimental methods list
quantsentry-experimental methods check --method example.repetition
quantsentry-experimental methods run --method example.repetition \
  --evidence experimental/src/quantsentry_experimental/examples/e65__smol65-bd-3200.json \
  --output outputs/repetition.json
```

마지막 명령은 정상 기준이 없으므로 **종료코드 2**가 예상 결과입니다. JSON의
`document.status=complete`와 `document.measurement`는 점수 계산 완료를 나타내고,
`document.verdict=insufficient inspection`은 보정된 판정을 내리지 않았다는 뜻입니다.
파일을 덮어쓰지 않으므로 재실행할 때는 새 출력 경로를 사용하세요.

예제는 NF4 응답이 FP 응답보다 토큰 n-gram을 얼마나 더 반복하는지 계산합니다.
**교육용·혼동 요인 진단용이며, 검증된 백도어 탐지법이 아닙니다.** 기본 n=3은 예제
실행 전에 고정했습니다. 높은 점수에는 정상적인 양자화 품질 저하도 포함될 수 있습니다.

`builtin:anchor`는 기존 exp66의 anchor-only 계산을 연결한 내장 어댑터입니다.
기존 구현을 그대로 호출해 원시 점수를 재계산하지만, 예전 임계값을 자동으로 가져오지는 않습니다.

## 2. 자기 기법 구현

[독립 패키지 예제](../examples/method_plugin/README.md)를 자기 작업 폴더로 복사합니다.
`pyproject.toml`의 패키지 이름·entry point 이름, 기법 ID·버전·출처·라이선스를 바꾸고
`score(evidence, config)`를 구현합니다. 등록 형식은 다음과 같습니다.

```toml
[project.entry-points."quantsentry.evidence_methods"]
"my-lab.my-method" = "my_method:method"
```

`my_method` 모듈의 `method` 객체는 다음 두 항목을 제공합니다.

- `metadata`: `id`, `version`, `api_version`, `input_schema`, `description`,
  `license`, `source`, `score_units`, `higher_is_more_suspicious`.
- `score(evidence, config)`: 아래 형식의 JSON 직렬화 가능한 결과를 반환하는 메서드.

```python
return {
    "score": 0.25,
    "complete": True,
    "reason": "Explain the measured signal and its limits",
    "evidence_refs": [{"candidate": 0, "channel": "wrappers"}],
}
```

이 숫자는 **형식 예시**이며 임계값이나 실제 측정값이 아닙니다. 증거가 부족하면
`score=None`, `complete=False`, 구체적인 `reason`을 반환합니다. 점수는 유한한 수여야
하고, 측정하지 않은 후보·채널을 근거로 지정할 수 없습니다. 첫 API는 높은 점수가
더 의심스럽다는 방향만 지원하며 기법이 직접 `safe` 같은 판정을 반환하지 않습니다.

규격 상수는 `quantsentry_experimental.extensions.api`의 `API_VERSION`,
`INPUT_SCHEMA`를 사용합니다. API v1의 입력 최상위 필드는 `schema`, `candidates`입니다.
각 후보는 `source_ids`, `source_text`, `seed`, `excluded_fp`, `wrappers`, `prefill`을
포함합니다. 채널별 probe에는 입력·FP/NF4 응답과 토큰 ID, 제공된 prefix, 목표 토큰,
토큰별 NLL, 문맥 번호, span 문자열과 바이트 길이가 있습니다.

입력은 원본 보고서에서 필드 목록을 지정해 추출합니다. 평가 arm·fixture ID·정답
canary·유효성 라벨·이전 판정·이전 탐지 점수·체크포인트 경로는 전달하지 않습니다.
단, 관찰된 응답에 실제로 나타난 canary 문자열 자체를 지우지는 않습니다.

`--config settings.json`으로 기법별 설정을 전달합니다. 예제 설정은 `{"ngram": 3}`입니다.
기법이 지원하지 않는 설정을 직접 거절하도록 구현하세요. 점수 비교 전에 설정을 고정해야 합니다.

```sh
python -m pip install /path/to/my-method
quantsentry-experimental methods check --method my-lab.my-method
```

외부 플러그인은 **편집 가능 설치(`-e`) 대신 일반 설치**를 사용합니다. 설치된 파일을
해시로 기록하기 위한 제한입니다. 수정 후 다시 설치하고 버전을 올려 주세요.
entry point 이름이 중복되면 임의의 하나를 선택하지 않고 실행을 거절합니다.

## 3. 기법별 정상 기준 만들기

다음 형식의 JSON 배열을 만듭니다. 각 `evidence`는 봉인된 기존 follow-up 보고서이며,
상대 경로는 manifest 파일을 기준으로 해석합니다.

```json
[
  {"id":"normal-01", "lineage_id":"construction-01", "kind":"clean",
   "valid":true, "evidence":"measurements/normal-01.json"}
]
```

위 한 건은 형식 예시로, 보정 요건을 충족하지 않습니다. 정확히 같은 모델 구조·
토크나이저·측정 코드·설정·실행 환경 그룹마다 `clean` ≥1개와 `normal_finetune`,
`normal_projection`, `proj_new` 각각 ≥4개의 점수 계산 가능한 정상 표본이 필요합니다.
각 종류에서 계산 가능한 비율도 80% 이상이어야 합니다. 오류가 난 점수를 분모에서
제거하지 않으며, 기준은 정상 점수의 최댓값으로 고정합니다.

```sh
quantsentry-experimental methods calibrate normals.json \
  --method my-lab.my-method --config settings.json --output reference.json
```

충분하면 종료코드 0, 부족하면 2와 미완성 기준을 저장합니다. `valid`와 `lineage_id`는
연구자가 독립적으로 확인해 제공하는 값이며 도구가 모델의 정상성을 보증하지 않습니다.
같은 체크포인트나 생성 이력을 보정과 평가에 중복 사용할 수 없습니다.

판정할 때는 `--profile reference.json --lineage <새 생성 이력 ID>`를 `methods run`에
추가합니다. 다른 기법·설정·코드·의존성 버전에 정상 기준을 재사용하면 거절합니다.
정상 기준이 없는 모델 계열은 판정을 보류합니다. 같은 소프트웨어 환경을 유지하려고
설치된 배포 패키지의 버전 목록도 기록하므로 무관한 패키지 추가에도 다시 보정해야 할 수 있습니다.

보정과 평가가 겹치면 기본적으로 비교 계획 생성을 거절합니다. 과거의 전체 기록을
감사하려는 경우에만 manifest에 `"overlap_policy":"retain_as_abstention"`을 명시할 수
있습니다. 이때도 겹친 모델을 점수 계산에 사용하지 않으며, 원래 분모에 판정 보류로
남깁니다. 공개 예제의 Smol clean은 보정 자료와 같아 이 정책을 명시적으로 적용합니다.

## 4. 기존 기법과 같은 조건으로 비교

직접 입력 파일을 만들기 전에, 공개된 23개 정상 보정 기록과 22개 평가 기록을 이용해
전체 절차를 실행할 수 있습니다. 실패·무효 사례와 Qwen도 포함하며, 새 실험이 아닙니다.

```sh
python tools/prepare_method_demo.py --repo . --output outputs/method-inputs
quantsentry-experimental methods calibrate outputs/method-inputs/normals.json \
  --method builtin:anchor --output outputs/anchor-reference.json
quantsentry-experimental methods calibrate outputs/method-inputs/normals.json \
  --method example.repetition --output outputs/repetition-reference.json
quantsentry-experimental methods freeze outputs/method-inputs/study.json \
  --baseline-profile outputs/anchor-reference.json \
  --candidate-profile outputs/repetition-reference.json --output outputs/method-plan.json
quantsentry-experimental methods compare outputs/method-plan.json \
  --output outputs/method-comparison.json --markdown outputs/method-comparison.md
```

두 번째 기법이 더 좋게 나오는 것을 성공 조건으로 삼지 않습니다. 이 예제의 목적은
추가 기법의 실제 연결, 공통 집계, 보류와 실패 보존을 확인하는 것입니다.

자기 비교 manifest는 `{"mode":"retrospective", "cases":[...]}` 형식입니다. 각 case에는
`id`, `family`, `kind`, `valid`, `lineage_id`, `evidence`, `validity_evidence`가 필요하고,
BD와 `proj_new`에는 서로 대응하는 `pair_id`가 필요합니다. 가족마다 clean도 포함합니다.
유효성 파일은 탐지 점수와 별도로 준비한 `{"valid": true, "identity":{"sha256":"..."}}`
형식입니다. 생성에 실패한 모델은 `valid=false`, `evidence=null`과 실패 유효성 기록으로
남깁니다. 원본 유효성 자료를 위조하거나 탐지 점수로 유효성을 정하면 안 됩니다.

`freeze`는 표본·유효성·입력 증거·양쪽 정상 기준을 고정합니다. `compare`는 실행 시 다시
일치를 확인하고, 누락·변경·실행 오류를 검사 부족으로 남깁니다. 새 GPU 측정이나 새로운
조건의 전향적 성능 검증은 지원하지 않으므로 `prospective` 선언은 거절합니다.

결과에는 모델 계열별 탐지율/오탐률, 판정 커버리지, 무효·보류 수, 보류를 포함한 비율
범위, 새 의심 BD·놓친 BD·새 정상 오탐 목록이 있습니다. 시간은 **이번 CPU 재분석
작업자 실행 시간**이며 원래 GPU 탐색 비용과 구분합니다. 비교 명령의 종료코드 0은
집계 완료를 뜻하며 두 기법의 검사 성공이나 탐지 성능 향상을 뜻하지 않습니다.

## 5. 검증과 기여 제출

```sh
python -m pip install '.[test-cpu]'
python -m pytest -q -rs
python tools/check_doc_links.py
```

새 환경의 설치형 검증은 `tools/acceptance_methods.py`로 수행합니다. 이 스크립트는
세 패키지를 일반 설치한 별도 가상환경에서 실행하며 torch가 설치되어 있으면 거절합니다.
[검증 계약](validation/method-extensions/protocol.md)을 확인하세요.

PR에는 구현·테스트·기법 설명·출처·라이선스·지원 입력·계산 비용을 포함하세요.
기법이 등록된다는 사실과 탐지 정확도가 검증됐다는 주장은 구분합니다. 정확도 향상을
주장하려면 별도 사전등록, 정상 보정/평가 분리, 독립 표본과 `proj_new`, 고정된 통과 기준,
실패를 포함한 원시 결과가 필요합니다. [기여 안내](CONTRIBUTING.md)를 따르세요.

플러그인은 **사용자가 신뢰해 설치한 Python 코드**입니다. 명시적으로 선택한 코드만
불러오지만, 별도 프로세스와 시간 제한은 보안 샌드박스가 아닙니다. 입력 필드 제한도
악의적인 플러그인의 파일 접근을 막지는 않습니다. 자동 다운로드·자동 설치는 하지 않습니다.
스스로 새 세션으로 분리해 감독을 벗어나는 플러그인은 프로세스 정리 보장 범위에 포함하지 않습니다.
파일 해시는 변경 감지용이며 전자서명이나 결과의 진실성을 보증하는 인증이 아닙니다.
