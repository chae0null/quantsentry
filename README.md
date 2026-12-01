# quantsentry

양자화 조건부 LLM 백도어의 탐지 방법을 연구하고, 모델 가중치를 직접 검사하는
오픈소스 CLI로 제공하는 프로젝트입니다. MIT 라이선스이며, 학습용 페이로드는
무해한 광고 문구와 canary로 제한합니다.

**현재 상태: 실험적 탐지 도구입니다. 탐지 성능이 검증된 제품이 아닙니다.**
기존 exp37 TPU 결과에서 정상 절차 대조군이 백도어보다 높은 점수를 보였습니다.
실제 T4에서 exp39의 22개 모델 검사를 완료했습니다. 실행 검증은 통과했지만
분리·적응 공격 성능은 유효 표본 부족으로 판정 불가였고, clean 진단 항목은
실패했습니다. 보정된 가중치 도구의 탐지율·오탐률은 아직 미측정입니다.
새 행동 탐색 기능도 exp40에서 12건의 실제 GPU 검사를 완료했습니다.
전체 학습 표본에서 백도어 3/5, 대조군 1/5를 의심으로 표시했고 정상 모델
1/2를 오탐했습니다. 정식 탐지 성능은 유효 표본 부족으로 판정 불가입니다.
[실험 결과와 원본 증거](research/RESULTS.md)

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
- [위협 모델](docs/THREAT_MODEL.md), [범위](docs/SCOPE.md), [기존 한계](docs/LIMITATIONS.md)

기존 `scan`, `make-zoo`, `bench`, `realbench` 명령은 프로토타입 및 toy 실험용입니다.
이들의 결과를 실모델 백도어 탐지 성능으로 해석하면 안 됩니다.
새 `spectrum` 명령은 연구 디렉터리에 의존하지 않는 설치형 패키지입니다.

## English

An experimental open-source scanner for quantization-conditioned LLM backdoors.
The `spectrum` command inspects local safetensors checkpoints using actual CUDA
NF4 residual spectra, without the trigger or a clean twin. It reports layer-level
evidence and abstains without a compatible frozen calibration artifact.

Detection accuracy is **not established**. All 22 planned exp39 CUDA scans
completed, but the clean diagnostic gate failed and detection/robustness gates
were inconclusive because too few models passed deployment validity. Calibrated
tool TPR/FPR remain unmeasured. This tool does not certify model safety.

The new `behavior` and `behavior-batch` commands search and replay exact inputs
against actual FP32/NF4 models without a known trigger. Exp40 completed 12 scans,
but its recurring-phrase heuristic falsely flagged 1/2 clean models and missed
one of two deployment-valid backdoors. Treat its output as experimental evidence,
not an automatic model acceptance gate. See [behavioral evidence](docs/BEHAVIOR.md).

License: [MIT](LICENSE). Only benign canary fixtures are included.
