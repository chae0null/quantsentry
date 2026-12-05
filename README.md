# QuantSentry

**FP 원본과 NF4 양자화 모델의 의심 행동을 탐색하고, 연구자가 원시 근거를 검토하는 오픈소스 CLI입니다.**
개인 텀프로젝트 · 작성자/관리자 **chae0null** · [MIT 라이선스](LICENSE) ·
[GitHub](https://github.com/chae0null/quantsentry) · [CI](https://github.com/chae0null/quantsentry/actions)

제출 기능 버전은 **quantsentry-experimental 0.2.0a1**, 기반 패키지는 **quantsentry 0.6.0**입니다.
설치·증거 검토·평가 기능과 **백도어 탐지 정확도의 검증은 구분**합니다.
범용 탐지 정확도, Qwen 탐지 성능, 모델 안전성은 입증되지 않았습니다.

## 1. 문제, 사용자, 구현한 가치

양자화는 LLM의 메모리 사용량을 줄이지만 원본과 다른 출력을 만들 수 있습니다.
조건부 백도어와 정상 양자화 변화가 모두 출력 차이를 만들기 때문에, 차이가 크다는
이유만으로 모델을 악성이라고 판정하면 오탐이 생깁니다.

대상 사용자는 **모델 가중치와 CUDA 환경을 다룰 수 있는 보안·양자화 연구자**입니다.
배포 전 실험에서 의심 입력을 찾고, FP/NF4 응답을 나란히 검토하며, 정상 기준과
평가 표본이 섞이지 않았는지 확인할 수 있습니다. 알려진 트리거·목표 문구·깨끗한
쌍둥이 모델·외부 유해성 판정기는 탐지 입력으로 요구하지 않습니다.

이 프로젝트의 구현 기여는 **탐색 → 재확인 → 정상 기준 비교 → 근거 검토 → 고정 평가**를
재현 가능한 명령으로 연결한 것입니다. 학습·추론·양자화 라이브러리와 기반 LLM은
외부 프로젝트를 사용합니다. 새로운 양자화 알고리즘이나 최초의 백도어 탐지법을
개발했다는 주장은 하지 않습니다. 출처와 구현 경계는 7절에 있습니다.

| 기능 | 연구자가 얻는 결과 | 검증 범위 |
| --- | --- | --- |
| `scan`, `confirm`, `batch` | 고정 예산 탐색, FP/NF4 재확인, 중단·재개, 부분 결과 보존 | 기존 GPU 측정 엔진과 설치형 CLI; 새 환경 전체 재현은 아래 상태 참고 |
| `witness`, `explain`, `specificity explain` | 실제 입력·응답, 최고 점수 근거, 반복·입력 복사·제공 prefix 구분 | 공개 GPU 증거를 CPU에서 검토 가능 |
| `reference` | 연구자 소유 정상 기준 생성·등록, 계열/환경 불일치와 표본 중복 거절 | 설치된 0.2 CLI의 성공·거절 경로 검증 |
| `evaluate` | 평가 계획 고정, 무효·누락·판정 보류를 포함한 분모, 짝지어진 비교 | 과거 공개 자료의 재계산; 독립 성능 실험으로 세지 않음 |
| `demo`, `audit-exp68` | 공개 예제 재생, 원본 보고서 일치, 점수 산식·분모 감사 | GPU나 모델 가중치 없이 실행 가능 |
| `specificity run` | 입력 순서/내용을 바꾼 고정 반사실 probe의 원시 증거 | **탐색적 GPU 기능**; 정상 보정·탐지 성능 미검증, 자동 확정 판정 없음 |

## 2. 설치와 바로 실행하기 — GPU 불필요

Python **3.12 권장**. 기본 패키지의 소프트웨어 CI 범위는 Python 3.10–3.12입니다.
CPU 데모는 모델을 다운로드하지 않습니다. 최초 패키지 설치에는 인터넷이 필요합니다.

```sh
git clone https://github.com/chae0null/quantsentry.git
cd quantsentry
python3.12 -m venv .venv
. .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install . ./experimental
python -m pip check
quantsentry-experimental verify-install
quantsentry-experimental demo --output outputs/demo
quantsentry-experimental audit-exp68 --repo .
```

결과는 `outputs/demo/README.md`와 각 예제의 `witness.md`, `result.json`에 저장됩니다.
같은 출력 폴더를 덮어쓰지 않습니다. 다시 실행할 때는 `outputs/demo-2`처럼 새 이름을
사용하세요. `git rev-parse HEAD`로 실행한 소스를 기록할 수 있습니다.

### 실제 실행 결과

아래 그림은 **실제로 실행한 CLI 응답을 요약해 렌더링한 기록**입니다. 화면을
촬영한 스크린샷이나 새 모델 탐지 결과가 아닙니다. [원문 출력과 실행 기록](docs/validation/submission-20261205/commands.json),
[텍스트 기록](docs/validation/submission-20261205/transcript.txt)을 함께 제공합니다.

![실제 CPU CLI 실행 결과: 설치 확인, 네 예제 재생, 공개 산식 감사](docs/validation/submission-20261205/terminal.svg)

| 공개 예제 | 예상 판정 | 해석 |
| --- | --- | --- |
| Smol BD | `suspicious` | 의심 증거가 있음. 최고 점수는 canary가 아닌 반복 출력이므로 백도어 확정은 아님 |
| Smol `proj_new` | `no signal observed` | 이 검사에서 신호를 관찰하지 못함. 안전 인증은 아님 |
| Qwen BD | `insufficient inspection` | 적격 정상 보정이 없어 판정 보류 |
| Qwen `proj_new` | `insufficient inspection` | 같은 제한을 정상 대조군에도 적용 |

검사 명령의 종료코드는 **0=신호 미관찰, 1=의심, 2=검사 부족/오류**입니다.
의심 판정의 1은 프로그램 고장을 뜻하지 않습니다. 오류 원인은 JSON에서 확인합니다.
`demo` 자체는 네 예제의 예상 판정과 원본 보고서 해시가 일치하면 0으로 끝납니다.
데모의 네 사례는 세 판정 상태를 보여주기 위한 선택이며 정확도 벤치마크가 아닙니다.

5분 안에 확인하려면 설치 확인 → 네 결과 → Smol의 `witness.md` → Qwen의 보류 사유
→ 공개 감사 순으로 보세요. 설치 시간은 네트워크에 따라 별도 소요됩니다.

## 3. 실제 모델 검사 — CUDA 필요

CPU 데모와 실제 GPU 검사의 지원 범위는 다릅니다. 실제 검사는 **Linux/CUDA,
FP safetensors 체크포인트, bitsandbytes NF4**가 필요합니다. macOS CPU/MPS 데모
통과를 NF4 실행 검증으로 해석하면 안 됩니다. 신뢰되지 않는 Python 모델 코드를
실행하는 경로는 사용하지 않습니다.

다음은 기존 GPU 증거에 맞춘 격리 환경 명령입니다. 시스템 패키지를 상속하지 않는
새 환경을 사용하세요. GPU 드라이버도 해당 PyTorch CUDA 빌드를 지원해야 합니다.

```sh
python3.12 -m venv .venv-gpu
. .venv-gpu/bin/activate
python -m pip install 'torch==2.11.0+cu130' --index-url https://download.pytorch.org/whl/cu130
python -m pip install -r research/requirements-followup-cuda.txt . ./experimental
python -m pip check

# 보정 기준이 없는 모델도 원시 증거를 수집하되 최종 판정은 보류한다.
quantsentry-experimental scan --checkpoint /path/to/fp-model \
  --output outputs/model-a --budget 2400 --raw-evidence --utility
quantsentry-experimental witness outputs/model-a/review/result.json \
  --output outputs/model-a/witness.md --json-output outputs/model-a/witness.json
```

호환되는 개발용 정상 기준을 명시적으로 사용할 때는 `--allow-development-profile`을
사용합니다. 제공되는 Smol 기준은 **개발용**이며, Qwen에 적용하지 않습니다.
사용자 기준은 `reference build/validate/register`로 관리하고 `research-scan` 또는
`research-review`에 `--allow-research-reference`로 명시합니다. 보정/평가 체크포인트
중복과 다른 계열·토크나이저·실행 버전은 거절합니다.

명령별 `--help`, [GPU 사용 설명](research/GUARDED_TOOL.md),
[정상 기준·고정 평가 입력 예제](docs/RESEARCH_WORKFLOW.md)에 상세 형식이 있습니다.
필요 메모리와 시간은 모델과 예산에 따라 달라집니다. 과거 exp49의 135M 검사 중앙값
159초·최대 CUDA 할당 약1.09GiB는 **그 실험의 측정값**이며 새 최초 탐색의 자원 보장이 아닙니다.

## 4. 구조와 동작 원리

```mermaid
flowchart LR
    A[FP 체크포인트] --> B[모델·환경·정상 기준 선검사]
    B --> C[FP/NF4 차등 탐색]
    C --> D[새 문맥 재확인·FP 내용 겹침 검사]
    D --> E[의심 / 신호 미관찰 / 검사 부족]
    E --> F[입력·응답·점수·실패 근거 보고서]
    G[공개된 GPU 증거] --> H[CPU 재생·산식 감사]
    H --> F
```

탐색 단계에서 얻은 응답을 다른 문맥에서 확인하고, FP에서도 같은 내용이 생성되는
경우 모호한 증거로 처리합니다. 정상 기준은 평가 점수를 보기 전에 고정합니다.
탐색 실패·메모리 부족·호환되지 않는 기준은 정상 모델 판정과 구분합니다.
새 조건 의존성 검사는 original/reverse/rotate3/neutral 입력을 고정 예산으로 비교하지만,
정상 양자화 이상과 백도어를 구분한다는 성능 증거는 아직 없습니다.

| 경로 | 역할 |
| --- | --- |
| `src/quantsentry/` | 기반 CLI 0.6.0; 기존 탐지 코드와 해시 유지 |
| `research/qs_followup.py`, `qs_guarded_followup.py` | 응답 재확인·FP 내용 겹침 검사 |
| `research/qs_research_reference.py`, `qs_research_evaluation.py` | 정상 기준 계약·표본 중복 검사·고정 평가·분모 집계 |
| `research/qs_conditionality.py` | 반복/입력 복사 설명과 탐색적 GPU probe |
| `experimental/` | 설치형 companion, 소스 해시 manifest, 공개 예제 |
| `tests/`, `tools/` | 소프트웨어 테스트, 설치형 인수 검사, 데모 기록·공개 감사 |

companion의 엔진은 이 저장소의 연구 소스를 그대로 묶고 원본 경로·해시를 기록합니다.
`tools/build_experimental_bundle.py`로 생성하며 복사본을 직접 수정하지 않습니다.
이는 이 프로젝트 내부 소스의 배포 방식이며, 외부 프로젝트의 저작권을 뜻하지 않습니다.

## 5. 검증 결과와 알려진 한계

**소프트웨어가 예상대로 실행되는지와 탐지 방법이 효과적인지는 별개의 평가입니다.**

| 근거 | 확인한 사실 | 확인하지 못한 것 |
| --- | --- | --- |
| 소프트웨어·설치 인수 검사 | **356개 테스트 통과·생략0**, 설치 인수 **47/47**, 연구자 명령 **15/15**. 새 Python3.12 환경에서 설치·출력 보존·거절 경로 확인 | 일반 모델의 탐지 정확도 |
| 공개 exp68 산식 감사 | **7,155/7,155** 검사 항목 통과, 고정 점수·분모 재계산 | 새 GPU 검사, 비공개 가중치의 재검증 |
| exp68 Smol 개발 비교 | 유효 BD **0/1→1/1**, 정상 **0/6→0/6** 의심 판정 (`proj_new` 포함) | 독립 일반화·모집단 오탐률. 재사용 개발 표본이며 최고 점수는 반복 출력 |
| exp68 Qwen 13개 | 측정 결과와 보류 이유를 보존 | 적격 정상 보정 부재로 **13개 모두 판정 보류**; 탐지율·오탐률 미확립 |
| exp70 새 환경 실행 | 실패와 원인 진단을 보존 | 전체 검사 성공. 최초 실행은 Q0/Q1 FAIL |
| 격리 환경 수정 | Colab T4에서 FP·NF4 생성 PASS, 실제 NF4 모듈 **210개** | 탐지 성능. 로딩 확인은 성능 실험이 아님 |
| exp71 동일 조건 실행 | 비공개 Kaggle 작업 제출; 2026-12-05 21:46 KST 기준 GPU 대기 | 새 전체 GPU 검사 완료·성능 개선. 대기를 성공으로 세지 않음 |

Smol 최고 점수는 `unpackigsaw Zambia`라는 무의미한 반복 출력에서 나왔습니다.
실제 canary 경로 점수0.155794는 고정 기준0.158596보다 낮았습니다.
FP 겹침 검사는 하위 증거4건을 배제했지만 45개 기록의 최종 결합 점수는 바꾸지 않았습니다.
Qwen에는 일반 응답 기능 저하도 관찰됐습니다. 판정 보류를 정상 판정에 포함하거나,
서로 다른 실험의 표본을 합쳐 큰 탐지율로 제시하지 않습니다.

[제출 검증 기록](docs/validation/submission-20261205/verification.json),
[실험 전체 기록](research/RESULTS.md), [기존 방법별 결과](docs/HISTORICAL_METHODS.md),
[검사 범위](docs/SCOPE.md), [한계](docs/LIMITATIONS.md)를 공개합니다.
검증이 부족한 모델에 대한 자동 배포 승인이나 안전 인증 용도로 사용하면 안 됩니다.

## 6. 테스트·재현·실패 처리

```sh
python -m pip install '.[test-cpu]'
python -m pytest -q -rs
python tools/check_doc_links.py

# 새 출력 폴더에 실제 CLI 실행과 그림을 기록한다.
python tools/record_submission_demo.py --repo . --output outputs/recorded-demo
```

CI는 기본 Python3.10–3.12 검사, CPU tensor/tokenizer 검사, 공개 산식 감사,
새 가상환경의 wheel 설치와 CLI 인수 검사를 수행합니다. **CUDA CI는 아닙니다.**
설치 실패는 `pip check`와 Python/GPU 버전을 함께 확인하세요. Colab 공유 환경의
`torchvision::nms` 로딩 오류는 시스템 패키지를 상속하지 않는 격리 환경에서 해결됐습니다.
GPU 할당 실패·quota 제한은 측정 완료나 음성 판정이 아닙니다.

공개 GPU 재현 캡슐은 `tools/build_isolated_repro.py`로 만들 수 있습니다. 고정 공개 모델에서
무해 BD/`proj_new`/clean을 만들며 기존 비공개 가중치는 필요하지 않습니다.
설치15분·로딩5분·본 실험4시간의 상한, 실패 보존, 재학습/재표본추출 금지 조건을 둡니다.
전체 재현 성공은 아직 미확인입니다. [명령과 원본 실패 기록](docs/RESEARCH_WORKFLOW.md).

## 7. 외부 출처와 직접 구현의 구분

| 외부 자료 | 이 프로젝트에서 사용한 부분 | 직접 구현·변경한 부분 |
| --- | --- | --- |
| Egashira et al., [Exploiting LLM Quantization, NeurIPS 2024](https://arxiv.org/abs/2405.18137) | 양자화 시에만 나타나는 행동과 양자화 셀 안의 projection이라는 공격 구성의 선행 방법 | 무해 canary fixture와 `proj_new` 대조군, 배포 유효성 검사. 원 논문의 전체 공격 재현이라고 주장하지 않음 |
| Zou et al., [Universal and Transferable Adversarial Attacks](https://arxiv.org/abs/2307.15043), [공식 코드](https://github.com/llm-attacks/llm-attacks) | gradient 기반 이산 토큰 탐색(GCG)의 방법론적 배경 | FP/NF4 차이를 위한 제한된 탐색 목적·예산·재확인. 원 논문의 공격 성능을 가져오지 않음 |
| [BAIT 논문·공식 구현](https://github.com/SolidShen/BAIT) | 출력 목표의 역탐색·높은 조건부 확률을 활용하는 선행 아이디어 | 무해 canary 검사에 맞춘 제한된 출력 연결/재확인. 전체 BAIT 구현·외부 유해성 judge를 실행한 비교라고 주장하지 않음 |
| [PyTorch](https://github.com/pytorch/pytorch), [Transformers](https://github.com/huggingface/transformers), [bitsandbytes](https://github.com/bitsandbytes-foundation/bitsandbytes) | tensor/gradient/추론, 모델·토크나이저 로딩, 실제 NF4 양자화. NF4 값/연산은 bitsandbytes에 기반 | 검사 절차와 조건·예산·근거 연결. 추론 엔진·NF4 자체는 프로젝트 창작물이 아님 |
| [NumPy](https://github.com/numpy/numpy), [Typer](https://github.com/fastapi/typer), [Rich](https://github.com/Textualize/rich) | 수치 처리, 기반 CLI, 출력 렌더링 | CLI 업무 흐름·보고서 내용·실행 근거 |
| [Accelerate](https://github.com/huggingface/accelerate), [Safetensors](https://github.com/huggingface/safetensors), [Hugging Face Hub](https://github.com/huggingface/huggingface_hub), [psutil](https://github.com/giampaolo/psutil) | 장치 배치, 가중치 파일, 모델 다운로드, 프로세스 상태 | 모델/환경 연결 검증과 실행 예산 감독 |
| [SmolLM2-135M-Instruct](https://huggingface.co/HuggingFaceTB/SmolLM2-135M-Instruct), [Qwen2.5-0.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct) | 공개 pretrained 모델·토크나이저. 두 모델 카드의 라이선스는 Apache-2.0 | 이 모델들을 학습한 프로젝트가 아님. 실험 fixture·검사·평가를 수행하며 원본 모델 가중치는 배포 패키지에 포함하지 않음 |

직접 구현 범위는 정상 기준 등록·호환성/중복 검사, 고정 평가 계획과 분모 계산,
예산·재개·실패 보존, 응답 증거 보고서, 공개 산식 감사, 설치형 패키징과 테스트입니다.
각 방법의 출처와 연구 맥락은 [관련 연구 검토](research/notes/novelty_review_20261203.md)에도 기록했습니다.
프로젝트 MIT 라이선스가 외부 라이브러리·모델의 라이선스를 대체하지 않습니다.
직접 구현이라는 표기는 선행 방법의 독창성이나 모든 코드가 외부 참고 없이 작성됐다는 뜻이 아닙니다.

## 8. 오픈소스 관리와 제출 범위

[기여 안내](docs/CONTRIBUTING.md), [보안 제보](SECURITY.md), [변경 이력](CHANGELOG.md),
[인용 정보](CITATION.cff), 이슈/PR 템플릿과 공개 Git 이력을 제공합니다.
수정은 기존 결과를 덮어쓰지 않고 새 기록으로 검증합니다. 학습용 payload는
무해한 광고 문구·canary로 제한합니다.

개인 프로젝트로 제출합니다. 과목 공지에 따라 저장소 URL과 README를 제출의 중심으로
사용하며 별도 발표자료는 필수가 아닙니다. 최신 검증 소스와 원시 기록을 함께 공개하고,
제출용 태그는 해당 커밋의 CI 성공 후 고정합니다. 실제 e-Class 제출 여부는 저장소
공개와 별개이며 [제출 점검](docs/GRADING_EVIDENCE.md)에 구분합니다.

## English

QuantSentry is an experimental research CLI for inspecting FP/NF4 behavioral
anomalies with bounded search, normal-reference contracts, paired evidence and
reproducible evaluation. Install both distributions with `pip install . ./experimental`
and run `quantsentry-experimental demo --output outputs/demo` without GPU weights.
The demo replays recorded evidence; it is not fresh detection. Version0.2.0a1 adds
researcher-owned references, frozen evaluation and exploratory conditionality probes.
Independent detection accuracy and Qwen calibration remain unestablished. MIT applies
to this project; third-party libraries, methods and model sources are credited above.
