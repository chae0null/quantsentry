# 보수적 응답 재확인 도구 (실험적)

`qs_guarded_tool.py`는 기존 응답 재확인 측정을 유지하면서 FP 내용 겹침 검사,
정상 기준 사전 확인, 배치 예산 예약을 추가한다. 기본 제품 탐지기로 승격한
버전이 아니다. 독립적으로 검증된 계열별 정상 기준은 아직 없다.

이 연구 소스의 동일한 바이트를 설치형 `quantsentry-experimental` 패키지에도
포함한다. `pip install . ./experimental` 후 아래의
`PYTHONPATH=src .venv/bin/python research/qs_guarded_tool.py` 대신
`quantsentry-experimental`을 쓸 수 있다. 근거 검토는
`quantsentry-experimental witness`다. 패키지는 소스·정상 기준·예제 체크섬을
먼저 확인한다. [설치·CPU 데모·제출 보고서](../docs/SUBMISSION.md).

## 사용

저장소 루트에서 실행한다. CPU에서 목록·계획·저장 결과 검토가 가능하고,
실제 모델 검사는 CUDA bitsandbytes NF4와 FP safetensors 원본이 필요하다.

이전 GPU 증거와 연결하려면 패키지 식별자도 같아야 한다. Linux CUDA 실행
환경은 별도 가상환경을 만들고 정확한 CUDA 배포본을 설치한다. 시스템의
torchvision 같은 패키지를 섞는 `--system-site-packages`는 사용하지 않는다.

```bash
python -m venv .venv-gpu
.venv-gpu/bin/python -m pip install 'torch==2.11.0+cu130' \
  --index-url https://download.pytorch.org/whl/cu130
.venv-gpu/bin/python -m pip install -r research/requirements-followup-cuda.txt
.venv-gpu/bin/python -c "import importlib.metadata as m; print({p:m.version(p) for p in ('torch','transformers','bitsandbytes')})"
```

이후 GPU 명령에서는 아래의 `.venv/bin/python`을 `.venv-gpu/bin/python`으로
바꾼다. macOS 로컬에서 실제 NF4 GPU 검증을 대체하지 않는다. PyPI의
`torch==2.11.0`은 모듈 출력이 같아 보여도 배포 식별자가 다를 수 있다.
그 차이를 무시하거나 저장 보고서의 버전 문자열을 고치면 안 된다.

```bash
PYTHONPATH=src .venv/bin/python research/qs_guarded_tool.py profiles
PYTHONPATH=src .venv/bin/python research/qs_guarded_tool.py plan models.json \
  --budget 2400 --per-model-budget 240 --setup-reserve 300
PYTHONPATH=src .venv/bin/python research/qs_guarded_tool.py review measurement-result.json \
  --output runs/review
```

`review` 입력은 기존 v1 응답 재확인 측정 결과다. 새 검사 출력에서는
`runs/model-a/measurement/result.json`에 해당한다. 이미 guard를 적용한
`review/result.json`을 다시 입력하면 프로토콜 불일치로 거절한다. 생성된
판정은 `summary.md`와 `overlap.md`에서 읽거나, 다음 명령으로 다시 표시한다.

```bash
PYTHONPATH=src .venv/bin/python research/qs_followup_tool.py explain \
  runs/model-a/review/result.json --output reviewed-evidence.md
PYTHONPATH=src .venv/bin/python research/qs_witness_review.py \
  runs/model-a/review/result.json --output winning-evidence.md \
  --json-output winning-evidence.json
```

`qs_witness_review.py`는 최고 점수를 만든 재확인 증거와 동점 증거 모두를
선택해 입력·FP/NF4 응답·제공한 prefix 길이를 보여준다. 전체 결합 판정을
실제로 지배했는지, 생성 응답 안에 같은 연속 토큰 구간이 얼마나 반복되는지도
표시한다. 반복 길이에 판정 기준은 없으며 점수나 판정을 바꾸지 않는 검토
명령이다. 짧은 목표 구간에 완전한 주기가 없어도 전체 응답은 반복될 수 있다.
기본 점수가 결합 최대값을 만들었다면 기존 전체 증거 보고서도 검토해야 한다.

manifest는 `[{"id":"model-a","checkpoint":"models/a","evidence":"a.json"}]`
형식이다. `evidence`는 선택이며 상대 경로는 manifest 위치를 따른다.
`plan --workers 2`는 외부 병렬 실행기의 예약 계산에만 쓴다. 이 CLI의 `batch`
실행은 단일 worker이며 모든 모델의 시간을 예약하지 못하면 GPU를 시작하지 않는다.
예약은 완료 보장이 아니다. 복원·CPU 선검사·느린 디스크는 별도 시간도 소모한다.

```bash
PYTHONPATH=src .venv/bin/python research/qs_guarded_tool.py confirm \
  --checkpoint /path/to/model --evidence baseline.json --output runs/model-a \
  --budget 240 --allow-development-profile --utility
PYTHONPATH=src .venv/bin/python research/qs_guarded_tool.py batch models.json \
  --output runs/batch --budget 2400 --per-model-budget 240 \
  --allow-development-profile
```

검사·검토·배치 명령의 종료 코드는 `0=신호 미관찰`, `1=의심`,
`2=검사 부족/실행 오류`다. `1`은 프로세스 고장을 뜻하지 않는다. 상세 사유와
실패 여부는 JSON을 확인해야 한다. `profiles`와 성공한 `plan`의 0은 검사 결과가 아니다.

`scan`은 `confirm`과 같지만 `--evidence` 없이 여섯 번의 탐색부터 시작한다.
탐색 시간이 추가되므로 더 큰 예산이 필요하다. `--resume`은 동일 checkpoint,
tokenizer, 환경, 소스, 설정에서만 이전 측정/완료 결과를 재사용한다. 실패도
각 `attempt-XXXX.json`에 보존하며 새 호출의 비용을 별도 기록한다.

제공되는 `smol-exp66-development` 기준은 이전 23개 정상 자료에서 만든
**개발용 기준**이다. 명시적으로 `--allow-development-profile`을 넣어야
사용된다. 기준 파일 체크섬과 모델/토크나이저/런타임/측정 소스 일치를 확인한다.
동일 참조 checkpoint를 평가하면 거절한다. 적합한 기준이 없으면 모델을
GPU에 올리기 전에 검사 부족을 기록한다. Qwen 기준은 제공하지 않는다.

기준 없는 모델의 원시 증거만 연구 목적으로 수집하려면 `--raw-evidence`를
명시한다. 이 경우에도 Qwen에 Smol 기준을 옮기지 않으며 판정은 검사 부족이다.
임의의 정상 기준을 가져오는 기능은 기존 `qs_followup_tool.py calibrate` 경로에
있지만, 새 도구의 등록된 기준 목록에는 독립 검증 없이 자동 편입하지 않는다.

## 판정과 원시 증거

추가 규칙은 생성된 FP 응답 어디에서든 목표와 연속 8토큰이 겹치거나,
비어 있지 않은 FP 응답 전체가 목표 앞부분의 짧은 형태이면 해당 W/P 증거를
배제한다. Unicode NFC와 공백만 정규화하며 대소문자를 유지한다. 먼저 제시한
출력 2토큰은 생성된 증거에 포함하지 않는다. 의미 동등성을 판별하지는 못한다.

기존 방법·점수·raw 증거는 보존하고 `guarded_anchor`, `guarded_combined`를
별도 보고한다. 새 점수는 기존 대응 점수보다 클 수 없으며 기존 정상 기준값도
낮추지 않는다. 따라서 동일한 기준에서 새 양성 판정을 추가하지는 않지만,
실제 백도어를 놓칠 수 있고 모집단 오탐률 보장은 아니다.

완료 결과는 `review/result.json`, `summary.md`, `overlap.md`에 저장된다.
원래 측정은 `measurement/`에 남고 보고서와 구현 해시를 함께 기록한다.
worker 제한 시간에는 모델 로드와 자식 프로세스가 포함된다. CPU 선검사는
남은 예산을 확인한 뒤 worker를 시작하므로 느린 입력 검사는 별도 지연이 될 수 있다.

- 종료 코드 0: 검사한 범위에서 신호 없음. 안전 인증이 아니다.
- 종료 코드 1: 명시적으로 허용한 개발용 기준을 넘는 의심 신호.
- 종료 코드 2: 미보정·범위 불일치·실행 오류·시간 부족 등 검사 부족.

## 검증 상태

exp67은 기존 GPU 결과 31개를 재사용한 CPU 분석이다. 독립 감사 963/963을
통과했고, FP와 겹친 하위 증거 4건이 배제됐지만 최종 점수는 모두 같았다.
14개 미완료 슬롯을 음성으로 세지 않았다. 새로운 탐지 성능을 입증하지 않는다.
exp68-R2는 같은 조건으로 남은14개를 Colab T4에서 완료했다. 전체45개 기록의
독립 감사7,407/7,407과 로컬334개 테스트가 통과했다. Smol 개발 표본에서
의심 판정은0/1→1/1, 정상 오탐은0/6으로 같았으나, 새 최고 점수는 canary가
아닌 무의미한 반복에서 나왔다. Qwen13개도 실행했지만 정상 보정이 없어
탐지율·오탐률은 미확립이다. [검증 설명](notes/guarded_tool_validation_20261204_ko.md)과
[실험 기록](RESULTS.md)의 exp68에서 성공·실패·비용을 함께 확인한다.

지금 쓸 수 있는 목적은 배포 전 연구용 비교 검사와 근거 검토다. 독립 평가,
충분한 정상 표본, 기능을 보존한 Qwen 평가 모델이 확보되기 전에는 자동 차단이나
안전 인증에 필요한 탐지 신뢰도를 갖췄다고 주장하지 않는다.
