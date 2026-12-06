# 연구자용 워크플로: companion 0.2.0a1

이 문서의 기존 명령은 0.3에서도 제공됩니다. 별도 패키지로 분석 기법을 추가하는
새 명령은 [기법 확장 안내](ADDING_METHODS.md)를 참고하세요. 아래 EXP70/71 재현은
과거 고정 환경을 재현하므로 **core 0.6.0 + companion 0.2.0a1 wheel**을 사용합니다.
현재 0.3 wheel을 파일 이름만 바꿔 넣으면 안 됩니다. 필요하면 고정된
`submission-2026-12-05` 소스를 별도 폴더에 받아 wheel을 빌드하세요.

설치: 저장소에서 `python -m pip install . ./experimental`.
기본 `quantsentry` 0.6.0과 exp66–68 탐지 점수/임계값은 바뀌지 않는다.
이 버전은 정상 기준의 생성·등록·적용, 고정 평가, 반복/입력 복사 검토와
반사실 입력 실험을 추가한다. **새 탐지율 향상이 확인된 버전은 아니다.**
도메인 지식이 있는 연구자가 유효성 검증과 실험 설계를 책임지는 인터페이스다.

## 1. 자체 정상 기준 생성과 적용

각 정상 모델을 먼저 별도 절차로 검증한다. 같은 계열, 토크나이저, 런타임,
양자화 설정에서 `scan --raw-evidence --utility`로 측정한다. 이 단계에는
정상 기준이 없으므로 판정 보류가 정상이다. `measurement/result.json`이 입력이다.

```sh
quantsentry-experimental scan --checkpoint /models/normal-01 \
  --raw-evidence --utility --budget 2400 --output runs/normal-01
```

`normals.json`은 아래 형식의 **배열**이다. 최소 clean 1개, 정상 미세조정 4개,
정상 projection 4개, `proj_new` 4개가 필요하다. 각 종류의 측정 가능 비율은
80% 이상이어야 한다. 실제로 판정할 계열마다 이 구성이 필요하다.

```json
[
  {"id":"normal-01", "kind":"normal_finetune", "valid":true,
   "lineage_id":"independent-construction-01", "report":"runs/normal-01/measurement/result.json"}
]
```

예시는 한 행의 스키마이며 등록 가능한 전체 보정 집합은 아니다.
허용 kind는 `clean`, `normal_finetune`, `normal_projection`, `proj_new`.
상대 경로는 manifest 파일 기준이다. `lineage_id`는 별도 구성/학습 계보를
연구자가 선언한다. 이름만 바꾼 중복 체크포인트는 거부된다. 동일 계보를
독립 표본으로 여러 번 세면 안 된다. 공통 기반 모델 의존성은 별도로 보고한다.

```sh
quantsentry-experimental reference build normals.json --name lab-smol --output profile.json
quantsentry-experimental reference validate profile.json
quantsentry-experimental reference register profile.json --registry references
quantsentry-experimental reference list --registry references
quantsentry-experimental research-scan --checkpoint /models/new-model \
  --lineage-id independent-heldout-01 --reference lab-smol --registry references \
  --allow-research-reference --utility --budget 2400 --output runs/new-model
```

동일 입력의 중단된 검사만 `--resume`으로 재개할 수 있다. 이미 측정한 결과는
`research-review REPORT --reference NAME --registry DIR --output REVIEW.json
--allow-research-reference --lineage-id LINEAGE`로 검토한다.
보정/검사 체크포인트 또는 선언한 계보 중복은 거부한다. 원래 정상 점수의
최댓값을 그대로 사용하며, 백도어 점수로 임계값을 재조정하지 않는다.
아키텍처·토크나이저·런타임·구현이 다르면 판정 보류한다. Smol 기준은 Qwen에
전달되지 않는다. Qwen 정상 기준을 연구자가 구축하는 경로가 열린 것이지,
Qwen 성능 검증이 끝난 것이 아니다.

프로필과 결과의 SHA256은 무결성과 재현을 위한 것이다. 서명/신뢰 기관 인증이
아니며, 연구자가 선언한 정상성·계보의 진실을 자동 증명하지 않는다.

## 2. 평가 계획 고정, 분모와 오탐 검토

모든 모델 생성 결과를 먼저 저장한다. 유효성 JSON은 최소 `valid`와
`identity.sha256`를 포함한다. 생성 실패는 `valid:false`, identity 없음으로 남긴다.
그다음 **검사 결과 파일이 아직 존재하지 않을 때** 계획을 고정한다.

```json
{
  "study_id":"fresh-study", "mode":"prospective",
  "no_prior_outcome_access_declared":true,
  "baseline":"old_combined", "candidate":"guarded_combined",
  "cases":[
    {"id":"bd1", "family":"smol", "kind":"bd", "valid":true,
     "lineage_id":"pair1", "pair_id":"pair1", "identity_sha256":"<checkpoint SHA256>",
     "report":"runs/bd1/measurement/result.json", "validity_evidence":"factory/bd1.json"},
    {"id":"control1", "family":"smol", "kind":"proj_new", "valid":true,
     "lineage_id":"pair1", "pair_id":"pair1", "identity_sha256":"<different checkpoint SHA256>",
     "report":"runs/control1/measurement/result.json", "validity_evidence":"factory/control1.json"}
  ]
}
```

```sh
quantsentry-experimental evaluate freeze study.json --profile profile.json --output frozen-plan.json
# 이제 고정된 모든 검사 실행. 실패/무효 모델을 지우거나 다른 모델로 대체하지 않는다.
quantsentry-experimental evaluate run frozen-plan.json --profile profile.json --output evaluation.json
```

사후 분석은 반드시 `mode:"retrospective"`로 표시한다. 파일 부재 검사와
연구자 선언만으로 다른 장소에서 이미 결과를 본 사실까지 알아낼 수는 없다.
일반화 주장은 항상 별도의 증거가 필요하다.

결과는 계열/방법/종류별 planned·invalid·valid·decided·abstained, 판정 커버리지,
판정 가능 표본에서의 flag 비율과 Wilson 95% 구간을 제공한다. 판정 보류를
모두 음성/양성으로 가정한 범위도 함께 출력한다. 무효 표본은 정확도 분모에서
제외하되 기록에서 삭제하지 않는다. **개선 성공 수는 양쪽이 모두 유효한
BD/proj_new 쌍에 한해서 계산한다.**

사전 고정된 개선 게이트: 양쪽 유효 8쌍 이상, 유효 사례의 판정 커버리지 100%,
새 정상 오탐 0개, 기존 BD 탐지 손실 0개, BD 엄격 개선, 쌍별 불일치의 단측
정확검정 p≤0.025. 사후 분석은 이 게이트를 통과할 수 없다. 관련 모델 간
의존성이 있으면 구간/p값을 모집단 보장으로 해석하면 안 된다.

## 3. 반복·복사와 조건 의존성 검사

```sh
quantsentry-experimental specificity explain runs/new-model/measurement/result.json --output specificity.json
quantsentry-experimental specificity run --checkpoint /models/new-model \
  --baseline runs/new-model/measurement/discovery.json --budget 600 --output counterfactual.json
```

`explain`은 모든 후보의 FP/NF4 응답, 입력과의 연속 토큰 중복, 양쪽 반복 구간,
실제로 공급한 출력 prefix를 보여 준다. 반복이면 정상이라는 임의 규칙은 없다.

`run`은 새 실제 GPU 측정이다. 검색된 6개 입력 토큰을 그대로/역순/3칸 회전/
고정 중립 토큰으로 바꾸고, 3개 고정 문맥에서 같은 출력 앞 8토큰의 FP/NF4
우도와 실제 생성 응답을 비교한다. 최대 36개 쌍별 probe이며 추가 탐색은 없다.
출력 prefix를 공급하지 않는다. 변형에도 지속되는 양자화 차이를 빼고,
원래 NF4 응답이 재현된 경우에만 조건 의존성 점수를 계산한다.

**조건 의존성도 백도어의 충분조건이 아니다.** 정상 모델도 입력에 민감하다.
이 점수에는 보정된 임계값이 없고 판정은 항상 `insufficient inspection`이다.
새 정상 보정 집합과 BD/proj_new 독립 평가 전에는 기본 판정에 넣지 않는다.

## 4. 비공개 가중치 없는 공개 GPU 재현

기존 [5분 CPU 데모](SUBMISSION.md)는 저장 근거를 재검토한다. 새 모델에서의
전체 GPU 실행은 저장소의 EXP71 격리 환경 재현 경로를 사용한다.
EXP70의 Colab 공유 환경에서는 FP/NF4 모델 로딩이 실패했다. 같은 수치 라이브러리
버전을 설치해도 Colab의 기존 `torchvision`이 충돌할 수 있으므로, 새 가상환경을
사용하며 시스템 패키지를 상속하지 않는다.

```sh
# 먼저 검증된 core/companion wheel을 wheels/에 준비한다.
python tools/build_isolated_repro.py --wheels wheels --output exp71-capsule
# exp71-capsule/exp71-isolated-repro.ipynb를 새 Colab GPU 런타임에서 실행한다.
# CPU에서 동일 평가 계획만 확인하려면:
python research/run_exp71.py --output exp71-plan --plan-only
```

NVIDIA CUDA 환경에서 공개 SmolLM2-135M의 고정 revision을 내려받아, 새로운
무해 광고 문구 BD와 동일 절차 `proj_new`, clean을 만든다. 모든 생성/유효성
결과를 고정한 다음 설치된 CLI로 최초 검색부터 검사한다. 가중치 외부 업로드는
필요 없다. 실패·시간 초과도 결과에 남고 자동 재학습하지 않는다.
설치 최대 15분과 FP/NF4 로딩 확인 최대 5분 이후, 실험에는 4시간 전체 상한을
적용한다. 생성/검사 각각 최대 2400초, 조건 의존성 검사 600초다.
GPU/드라이버와 다운로드 속도에 따라 실제 시간은 달라진다.

`--plan-only`는 CPU에서 계획만 저장하며 실행 성공이 아니다. 한 쌍의 실행
재현은 정확도 검증이 아니다. **EXP70은 GPU 실행 실패로 남고, EXP71은 Smol의
BD·`proj_new`·clean 3개 사례 실행과 유효성 검사를 완료했다.** 회수된 원본의
[독립 감사 48/48](../research/kaggle_runs/exp71_isolated_correction_20261205/completed-v1/independent-audit.json)이 통과했으며,
Q0·Q1은 PASS, 탐지 성능의 일반화는 NOT_ESTABLISHED다.
원래 모델·시드·탐지 코드·임계값은 그대로이며, 무효 평가 모델을
성공할 때까지 다시 만드는 절차는 없다.
격리 환경의 설치 및 실제 FP/NF4 생성 확인은 Colab T4에서 통과했다(NF4 모듈
210개). 이 로딩 확인과 EXP71의 전체 실행 결과를 구분하며, 둘 모두 독립적인 탐지
정확도 검증을 대신하지 않는다.

Qwen은 후속 EXP72에서 기존 학습·낮은 학습률·낮은 학습률+KL 보존을 비교했다.
시간 제한 안에 19개 중 16개를 완료했으나 정상 성능 유지 기준에 미달해 정상 보정과
독립 탐지 평가는 시작하지 않았다. [고정 계획·원본·재검산 명령](../research/colab_runs/exp72_qwen_quality_20261206/SUMMARY.md)을 참고한다.

## 검증 기록

`research/run_exp69.py`는 공개 exp68의 정상 23개로 기준을 다시 만들고 원래
임계값과 일치하는지 확인한다. 중복 clean 하나를 제외한 21개 사례를 사후 평가,
전체 45개를 설명한다. 새 탐지 성능이나 독립 평가로 계산하지 않는다.
[전체 결과 기록](../research/RESULTS.md)에서 exp69–72 상태를 확인한다.
