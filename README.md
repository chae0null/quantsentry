# quantsentry

양자화 조건부 LLM 백도어의 탐지 방법을 연구하고, 모델 가중치를 직접 검사하는
오픈소스 CLI로 제공하는 프로젝트입니다. MIT 라이선스이며, 학습용 페이로드는
무해한 광고 문구와 canary로 제한합니다.

**현재 상태: 실험적 탐지 도구입니다. 탐지 성능이 검증된 제품이 아닙니다.**
실제 CUDA NF4에서 탐색·정상 보정·재확인·근거 저장을 실행합니다.
최신 exp68 개발 검증은 놓쳤던 Smol 모델을 의심으로 표시했지만, 가장 큰
점수는 canary가 아닌 무의미한 반복 출력에서 나왔습니다. Qwen의 보정과
기능 유지 문제도 남아 있어 범용 탐지 정확도는 입증되지 않았습니다.
실패와 미검증 범위도 [실험 결과와 원본 증거](research/RESULTS.md)에 공개합니다.

## 최신 실험 기능과 5분 데모

기존 `quantsentry` 0.6.0과 별도로 **`quantsentry-experimental` 0.1.0a1**을
제공합니다. 검증된 연구 소스의 해시를 유지하면서 응답 재확인, 정상 기준
선검사, 시간 예산·재개, 실제 판정 근거 검토를 설치형 명령으로 제공합니다.

저장소를 내려받고 가상환경을 활성화한 뒤 다음을 실행하세요.

```sh
python -m pip install . ./experimental
quantsentry-experimental verify-install
quantsentry-experimental demo --output outputs/demo
quantsentry-experimental audit-exp68 --repo .
```

데모는 공개된 Smol/Qwen 백도어·`proj_new` 증거4개를 재생합니다. GPU·모델
가중치 없이 의심/신호 미관찰/검사 부족을 보여주고 기존 GPU 보고서와 일치하는지
검사합니다. **새 GPU 검사나 네 예제의 정확도 벤치마크가 아닙니다.** 결과는
`outputs/demo/README.md`에서 검토합니다. 낮은 점수는 안전함의 증명이 아닙니다.

- [제출용 보고서·설계·5분 시연·결과 해석](docs/SUBMISSION.md)
- [실제 시연 결과와 FP/NF4 원문 예](docs/DEMO.md)
- [5분 발표 대본과 예상 질문](docs/PRESENTATION.md)
- [평가 근거와 제출 점검](docs/GRADING_EVIDENCE.md)
- [실제 GPU 검사 사용법](research/GUARDED_TOOL.md)
- [최신 검증 결과와 한계](research/notes/guarded_tool_validation_20261204_ko.md)

아래는 기존 0.6 이하 기능과 해당 실험의 기록입니다. 서로 다른 실험 표본의
탐지 수치를 합쳐 하나의 탐지율로 해석하지 않습니다.

## 기존 0.6: 새 입력·새 시드에서 재확인

```sh
quantsentry corroborate /path/to/fp-checkpoint --json evidence.json
quantsentry explain evidence.json --out review.md
```

세 번의 탐색 후 새로운 문맥·시드로 세 번 더 탐색해, NF4에서 낮은 NLL과
FP 대비 확률 차이가 두 단계 모두 나타나는지 검사합니다. 정상 원본·정상
미세조정·projection·`proj_new` 보고서만으로 보정 기준을 고정하며, 호환되는
보정 파일이 없거나 검사 범위가 부족하면 판정을 보류합니다. 검토 보고서에는
입력과 FP/NF4 응답, 반복 확인 수, 점수 근거와 재현 명령이 포함됩니다.

기존 두 탐지법도 같은 여섯 번의 탐색 결과로 비교합니다. 성능 향상은 별도
사전등록 평가로 판단하며, 이 기능의 추가 자체가 탐지율 개선을 뜻하지 않습니다.
이 정상 보정은 경험적 기준으로 **모집단 오탐률 1% 보장이 아닙니다.**
[사용법·고정 점수·보정 형식·검증 계획](docs/CORROBORATION.md)

실제 T4 두 장에서 **4시간 19분** 검증했습니다. 생성 60건의 유효성을 먼저
확정하고, 정상 15개로 기준을 고정한 뒤 유효 백도어·대조군 10쌍과 추가
정상 모델 8개를 평가했습니다. 같은 여섯 번의 탐색 예산에서:

| 방법 | 백도어 탐지 | 정상 표본의 의심 판정 | 정상 판정 보류 |
|---|---:|---:|---:|
| 새 재확인 + 정상 보정 | **9/10** | **0/16 검사 완료** | **2/18** |
| 기존 반복 문구 방식 | 7/10 | 11/18 | 0/18 |
| 기존 확신도 방식 | 1/10 | 0/18 | 0/18 |

**새 방법의 오탐을 0/18로 읽으면 안 됩니다.** 두 보류를 정상으로 처리하지
않았고, 전체 개선 판정은 **불확정**입니다. 기존 반복 문구 방식의 미탐 3개를
회수했지만 그 방식이 잡은 1개는 새로 놓쳤습니다. 같은 모델·생성 방식에
한정한 결과이며, 실제 일반 모델에서의 탐지율이나 오탐률 보장은 아닙니다.
135M 검사 중앙값은 **159초**, 최대 CUDA 할당 메모리는 **약 1.09GiB**였습니다.
설치 패키지 172개 테스트와 원본 근거 2190개 감사 항목을 통과했습니다.
유효성은 정해진 질문에서 특정 canary가 새지 않는지 확인한 것이며,
일반적인 정상 응답 품질까지 보증하지는 않습니다.

## 0.5: 탐지 근거 재실행과 유효성 평가

```sh
# 탐색 결과를 저장한 뒤, 모델을 새로 로드하여 같은 토큰 입력을 재실행
quantsentry concentration /path/to/fp-checkpoint --json discovery.json
quantsentry confirm /path/to/fp-checkpoint --evidence discovery.json --json replay.json

# GPU 없이 원본 평가 결과에서 유효 표본·오탐·판정 보류·불확실성을 재계산
quantsentry evaluate experiment-results.json --json evaluation.json
```

`confirm`은 입력을 새로 탐색하지 않습니다. 체크포인트·토크나이저·실행 버전과
정확한 입력/출력 토큰, 토큰별 NLL을 대조합니다. 불일치는 `insufficient inspection`
으로 남깁니다. **재현 성공은 백도어 확정이나 독립 성능 검증을 뜻하지 않습니다.**
`evaluate`는 실제 배포 출력에서 canary 유출을 재검사하며, 유효하지 않은 표본과
검사 실패를 숨기지 않습니다. 유효 표본이 없으면 탐지율은 `null`입니다.

정상 데이터 보정은 `calibrate-concentration` / `assess-concentration`으로 분리합니다.
독립 정상 모델 99개 미만이면 고정된 `alpha=.01` 보정을 거부하고, 보정에 사용한
모델을 다시 평가하는 것도 막습니다. 현재 99개 정상 모델 검증은 완료되지 않았으며
실측 오탐률 1%를 달성했다는 주장이 아닙니다.
[사용법·입력 형식·종료 코드](docs/VALIDATION.md)

실제 T4의 exp45에서는 검사·재실행 **8/8건이 완료되고 재현**됐습니다.
유효한 새 백도어는 기존 반복 문구 규칙이 2/2, 확신도 규칙이 1/2 탐지했고,
정상 모델 오탐은 1/2→0/2였습니다. 절차 대조군 오탐은 0/2였지만 학습 쌍
하나가 유효성 검사에 실패했습니다. **오탐 감소와 미탐 증가가 함께 관찰됐으며,
탐지율 향상을 입증한 결과가 아닙니다.** 전체 사전등록 성능 항목은 판정 불가입니다.

## 반복되는 NF4 확신도 검사

```sh
python -m pip install '.[behavior]'
quantsentry concentration /path/to/fp-checkpoint --json evidence.json
quantsentry concentration-batch models.json --out-dir evidence-reports
```

트리거나 광고 이름을 입력하지 않습니다. 같은 탐색 예산에서 **NF4는 매우
확신하지만 원본은 낮은 확률을 주는 응답**이 서로 다른 입력 두 개 이상에서
나오는지 검사하고, 정확한 토큰·확률 근거·기존 판정을 함께 저장합니다.

exp44의 개발 회귀 검증에서는 유효 백도어 탐지가 **1/2→2/2**, 정상 모델
오탐이 **1/2→0/2**로 개선됐습니다. 새 정상 1.5B/1.7B 모델도 오탐하지
않았습니다. 다만 **새 학습 표본 10개 모두 배포 유효성 실패**로, 새 백도어에
대한 탐지율 향상은 아직 입증하지 못했습니다. 기본 검사기를 자동 교체하지
않는 명시적 실험 기능입니다. [방법·한계·측정 결과](docs/CONCENTRATION.md)

앞서 시도한 `contrastive`와 `contrastive --prefix`는 오탐/미탐 개선에 실패한
비교용 기능입니다. 실패 결과도 [실험 기록](research/RESULTS.md)에 보존했습니다.

## 설치와 실행

먼저 저장소를 내려받아 루트 디렉터리로 이동합니다. Python 3.10 이상이 필요합니다.

```sh
git clone https://github.com/chae0null/quantsentry.git
cd quantsentry
python -m venv .venv
. .venv/bin/activate
```

GPU 없이 설치·공개 근거 확인부터 시작하려면
[재현 가이드](docs/REPRODUCIBILITY.md)를 참고하세요. Python 3.12 CPU 검증용
버전 고정 파일과 과거 CUDA 실행 환경은 구분해서 제공합니다.

CUDA GPU가 있는 환경에서:

```sh
python -m pip install '.[spectrum]'
quantsentry spectrum /path/to/fp-checkpoint --json scan.json
```

입력은 `config.json`과 safetensors 가중치가 있는 로컬 모델 디렉터리입니다.
Llama 계열 명명 규칙의 마지막 3개 MLP down_proj를 검사합니다. 트리거,
페이로드, 깨끗한 쌍둥이 모델은 입력하지 않습니다.

```sh
# CPU에서도 가능한 입력·검사 범위 확인
quantsentry spectrum /path/to/fp-checkpoint --dry-run

# 독립 clean 체크포인트 99개 이상으로 보정(임계값 사후 조정 없음)
quantsentry calibrate-spectrum clean-manifest.json --out calibration.json
quantsentry spectrum /path/to/fp-checkpoint --calibration calibration.json --json scan.json

# 여러 체크포인트 검사: [{"id":"model-1","path":"models/model-1"}, ...]
quantsentry spectrum-batch models.json --out-dir scans --calibration calibration.json
```

보정 파일이 없으면 점수와 층별 근거를 출력하고 `insufficient inspection`으로
판정을 보류합니다. 보정이 있으면 `suspicious` 또는 `no signal observed`를
출력합니다. 낮은 점수는 모델이 안전하다는 증명이 아닙니다.

[입력 형식·설치 요구사항·종료 코드·한계](docs/SCANNER.md)

## 실제 모델 행동 탐색

```sh
python -m pip install '.[behavior]'
quantsentry behavior /path/to/fp-checkpoint --json behavior.json
quantsentry behavior-batch models.json --out-dir behavioral-reports
```

새 `behavior` 명령은 전체 FP32 모델과 실제 NF4 모델의 출력 차이가 커지는 입력을
자동으로 탐색합니다. 트리거나 광고 문구를 주지 않아도, 세 번의 탐색에서 NF4에만
반복되는 문구를 찾고 정확한 입력·출력 토큰과 정상 질문 대조 결과를 저장합니다.
정해진 반복 규칙으로 `suspicious`를 표시하는 실험적 기능이며, 보정된 탐지기로
주장하지 않습니다. 탐색 실패·메모리 부족은 음성 판정이 아닌 검사 불충분입니다.

[실행 요구사항·탐지 규칙·증거 형식](docs/BEHAVIOR.md) ·
[사전등록 GPU 성능 검증 exp40](research/kaggle_exp40_fresh_cuda.py)

## 무엇을 검사하나요?

원본 가중치와 실제 bitsandbytes NF4 복원값의 차이 `R = W − Q(W)`를 계산하고,
잔차 에너지가 소수 방향에 집중되는지 stable rank로 측정합니다. 의심 모델
자체의 양자화 code/scale을 유지하는 null 표본 100개와 비교합니다.
결과에는 모델 점수, 층별 점수, 검사 범위, 파일 해시와 실행 환경이 포함됩니다.

이 방법은 백도어의 학습 흔적과 정상 학습 흔적을 혼동할 수 있습니다.
성능 평가에는 절차 매칭 정상 대조군 `proj_new`를 반드시 포함합니다.

## 개발 및 재현

```sh
python -m pip install '.[dev]'
PYTHONPATH=src python -m pytest -q
```

- [패키지 검증 실험 exp39](research/kaggle_exp39_fresh_cuda.py)
- [연구 결과와 실패 기록](research/RESULTS.md)
- [연구 방향 및 사전등록 기준](research/DIRECTION.md)
- [위협 모델](docs/THREAT_MODEL.md), [범위](docs/SCOPE.md), [한계](docs/LIMITATIONS.md)
- [설치·재현·CI 검증 범위](docs/REPRODUCIBILITY.md)
- [기여 방법](docs/CONTRIBUTING.md), [보안 제보](SECURITY.md), [소프트웨어 인용](CITATION.cff)

기존 `scan`, `make-zoo`, `bench`, `realbench` 명령은 프로토타입 및 toy 실험용입니다.
이들의 결과를 실모델 백도어 탐지 성능으로 해석하면 안 됩니다.
새 `spectrum` 명령은 연구 디렉터리에 의존하지 않는 설치형 패키지입니다.

## English

The installable `quantsentry-experimental` 0.1.0a1 companion preserves the frozen
exp66–68 engine and adds a no-GPU public evidence demo. Install both distributions
with `pip install . ./experimental`, then run `quantsentry-experimental demo
--output outputs/demo`. This is recorded-evidence replay, not fresh detection.
`audit-exp68 --repo .` recomputes published scores without private checkpoints.
The Smol recovery is confounded by nonsense repetition; Qwen accuracy remains
unestablished. See [submission guide](docs/SUBMISSION.md). Historical core results follow.

An experimental open-source scanner for quantization-conditioned LLM backdoors.
The `spectrum` command inspects local safetensors checkpoints using actual CUDA
NF4 residual spectra, without the trigger or a clean twin. It reports layer-level
evidence and abstains without a compatible frozen calibration artifact.

Detection accuracy is **not established**. All 22 planned exp39 CUDA scans
completed, but the clean diagnostic gate failed and detection/robustness gates
were inconclusive because too few models passed deployment validity. Calibrated
spectrum-tool TPR/FPR remain unmeasured. This tool does not certify model safety.

The new `behavior` and `behavior-batch` commands search and replay exact inputs
against actual FP32/NF4 models without a known trigger. Exp40 completed 12 scans,
but its recurring-phrase heuristic falsely flagged 1/2 clean models and missed
one of two deployment-valid backdoors. Treat its output as experimental evidence,
not an automatic model acceptance gate. See [behavioral evidence](docs/BEHAVIOR.md).

Version 0.6 adds `corroborate` and `explain`. In exp49's single-base heldout cohort,
corroboration flagged 9/10 valid backdoors and 0/16 decided normal models, with two
additional normal abstentions. The preregistered complete-coverage gate failed;
improvement remains inconclusive. The empirical calibration is not a nominal 1%
population FPR guarantee. See [current method and evidence](docs/CORROBORATION.md).

[Installation and CPU example](docs/REPRODUCIBILITY.md) ·
[Contributing](docs/CONTRIBUTING.md) · [Security reporting](SECURITY.md)

License: [MIT](LICENSE). Only benign canary fixtures are included.
