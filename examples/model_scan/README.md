# 실제 모델로 첫 검사하기

이 예제는 공개 모델 파일을 준비한 뒤 GPU에서 FP/NF4 추론과 입력 탐색을 실행한다.
저장된 실험 결과를 재생하는 `demo`와는 별도의 경로다. Linux와 NVIDIA CUDA GPU,
Python 3.12를 사용한다. 기존 실행은 T4에서 확인했으며, GPU 드라이버가 아래 CUDA
PyTorch 빌드를 지원해야 한다. 준비 도우미와 설정은 `submission-2026-12-06-r3` 제출본에 포함한다.

## 1. 격리 환경 설치

저장소 루트에서 실행한다. 이미 같은 이름의 가상환경이 있다면 새 이름을 사용한다.

```sh
python3.12 -m venv .venv-gpu
. .venv-gpu/bin/activate
python -m pip install 'torch==2.11.0+cu130' --index-url https://download.pytorch.org/whl/cu130
python -m pip install -r examples/model_scan/requirements-cuda.txt . ./experimental
python -m pip check
quantsentry-experimental verify-install
python -c "import torch; assert torch.cuda.is_available(), 'CUDA GPU required'; print(torch.cuda.get_device_name())"
```

Colab에서도 기본 Python 환경에 덧설치하지 않고 새 가상환경을 사용한다.
셀 사이에서 활성화가 유지되지 않으므로 `.venv-gpu/bin/python`과
`.venv-gpu/bin/quantsentry-experimental`을 직접 호출한다.

## 2. 실험에 사용한 공개 원본 준비

```sh
python tools/prepare_example_model.py --preset smol --output outputs/first-smol
```

[presets.json](presets.json)에 모델 ID와 전체 revision을 고정했다.

| 선택 | 공개 모델 | 실험과의 관계 |
| --- | --- | --- |
| `smol` — 처음 권장 | SmolLM2-135M-Instruct | EXP47·70·71의 기반 모델과 같은 revision |
| `qwen` | Qwen2.5-0.5B-Instruct | EXP58·64·72의 기반 모델과 같은 revision. 전용 정상 보정은 미완성 |

준비 도우미는 가중치·설정·토크나이저를 내려받고, 파일 해시·shard 완결성·모델 구조·
채팅 템플릿을 CPU에서 확인한다. 가중치를 재학습하거나 GPU 검사를 실행하지 않는다.
공개 원본에는 이 프로젝트의 canary 학습을 적용하지 않았다. 학습된 백도어 사례를
검사하려면 아래의 세 모델 재현 경로를 사용한다.

```text
outputs/first-smol/
├── checkpoint/    # 원본 safetensors 가중치, config, 토크나이저
├── prepare.json   # 출처 revision, 파일 해시, 준비 완료/실패 기록
└── models.json    # 기존 plan/batch 명령에 전달할 상대 경로 manifest
```

이미 캐시에 있는 모델만 쓸 때는 `--offline`, 다운로드 캐시를 지정할 때는
`--cache-dir /path/to/cache`를 추가한다. 기존 출력 폴더는 덮어쓰지 않는다.
준비 실패도 `prepare.json`에 남기며, 재시도할 때는 새 출력 폴더를 사용한다.

## 3. 실제 FP/NF4 검사

```sh
quantsentry-experimental scan \
  --checkpoint outputs/first-smol/checkpoint \
  --output outputs/first-smol/scan \
  --budget 2400 --raw-evidence --utility
```

`scan`은 새 입력을 탐색하고 모델을 실제로 실행한다. `--raw-evidence`는 적격 정상
기준이 없는 경우에도 GPU 측정을 수행하도록 하는 옵션이다. 측정 완료와 최종 판정은
구분한다. 기본 예제는 정상 기준을 적용하지 않으므로 **종료코드 2·검사 부족**이 나올 수 있다.
같은 종료코드가 실행 오류에도 쓰이므로 아래 파일로 완료 여부를 확인한다.

- `scan/measurement/result.json`: 모델에서 새로 측정한 응답·토큰 점수·실제 NF4 모듈.
- `scan/review/result.json`: 최종 판정과 정상 기준 적용 여부.
- `scan/attempt-0001.json`, `scan/worker-0001.log`: 실행 오류·중단 원인과 진행 기록.

결과 파일이 없으면 완료된 검사로 간주하지 않는다. 같은 모델·환경·설정의 중단된
검사는 위 명령에 `--resume`을 추가할 수 있다. `--budget`은 완료 예상 시간이 아니라
실행 예산이다. 유효한 자체 정상 기준으로 판정하는 방법은
[연구자 워크플로](../../docs/RESEARCH_WORKFLOW.md)에 있다.

Qwen을 실행하려면 준비 명령의 `--preset qwen --output outputs/first-qwen`과 검사 경로를
함께 바꾼다. Qwen에 Smol 기준을 적용하지 않는다.

<a id="canary-suite"></a>

## 4. 무해 백도어·대응 대조군·정상 모델도 직접 만들고 검사하기

실험에 쓰인 비공개 학습 가중치를 받는 대신, 기존 EXP71 경로가 같은 공개 원본에서
**BD + `proj_new` + clean** 세 사례를 새로 만들고 실제 검사를 수행한다. 단일 공개
원본 검사보다 학습·유효성 검사 비용이 추가된다. 고정된 절차와 시드를 유지하고
생성 실패도 기록하며, 탐지율·오탐률을 추정하는 독립 성능 평가로 사용하지 않는다.

위 GPU 환경을 설치한 다음 저장소 루트에서 실행한다.

```sh
mkdir -p outputs
python research/qs_gpu_environment.py check --output outputs/smol-loading.json
python research/run_exp71.py --output outputs/smol-canary-suite \
  --loading-evidence outputs/smol-loading.json
```

로딩 확인이 실패하면 본 실험을 시작하지 않는다. 완료 후 주요 파일은 다음과 같다.

| 경로 (`outputs/smol-canary-suite/` 기준) | 내용 |
| --- | --- |
| `exp71_results.json` | 세 사례의 실행 완료와 canary 유효성 결과 |
| `results/frozen-validity.json` | 검사 전에 고정한 모델 유효성, 실패 사례 포함 |
| `results/checkpoints/exp70-bd/` | 새로 만든 무해 백도어 FP 체크포인트 |
| `results/checkpoints/exp70-proj_new/` | 같은 절차의 대응 대조군 FP 체크포인트 |
| `results/scans/` | 세 모델의 실제 입력 탐색·FP/NF4 측정 결과 |

모델 생성에 실패하면 해당 체크포인트가 없을 수 있다. 준비·실행의 성공과 백도어
탐지의 성공을 구분한다. 지난 실험과 동일한 점수나 의심 판정을 보장하지 않는다.
완주 결과의 재계산은 다음 명령으로 수행한다.

```sh
python research/audit_exp71.py --folder outputs/smol-canary-suite \
  --output outputs/smol-canary-audit.json
```

## 5. 내 모델로 바꾸기

위 준비 도우미는 처음 사용할 공개 예제용이다. 자기 모델은 다운로드 도우미를 거치지
않고 `scan --checkpoint /path/to/fp-model`에 직접 전달한다. config·토크나이저·
safetensors가 들어 있는 HF 형식의 원본 FP 체크포인트가 필요하다. 이미 양자화한
GGUF/GPTQ/AWQ 파일이나 병합하지 않은 LoRA adapter만으로는 이 경로를 실행할 수 없다.

현재 구조 검사에는 Llama 계열처럼 마지막 세 MLP `down_proj` 가중치가 필요하다.
자세한 요구사항과 판정 기준 적용은 [README의 사용자 모델 검사](../../README.md#gpu-inspection)를 따른다.

## 확인 범위

새 준비 도우미의 검증은 공개 원본 파일과 CPU 입력 검사, 실패·덮어쓰기 거절에 대한 것이다.
실제 Smol·Qwen의 캐시된 고정 revision으로 준비를 완료했고 원본과 파일 해시가 일치했다.
전체 CPU 테스트406개(추가10개), 생략0개가 통과했다. 새 네트워크 다운로드와 GPU 완주를
검증한 기록은 아니며 [검증 원문](../../docs/validation/model-quickstart/verification.json)에 범위를 남겼다.
실제 NF4 검사는 CUDA 환경에서 위 `scan` 명령을 실행해야 한다. EXP71의 기존 완료 기록은
[공개 원본 감사](../../research/kaggle_runs/exp71_isolated_correction_20261205/completed-v1/independent-audit.json)에 있다.
