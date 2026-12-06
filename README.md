# QuantSentry

**최신 Release · 최종 제출 버전: [submission-2026-12-06-r5](https://github.com/chae0null/quantsentry/releases/tag/submission-2026-12-06-r5)**

**LLM 모델 파일을 받아 양자화 전후의 의심 행동을 탐색하고, 입력·응답 근거를 남기는
연구자용 오픈소스 백도어 검사 도구입니다.**

| 넣는 것 | 도구가 하는 일 | 얻는 결과 |
| --- | --- | --- |
| 공개 예제 또는 사용자의 **원본 모델 가중치** | 원본(FP)·4비트 양자화(NF4) 비교 → **의심 입력 탐색·응답 재확인** | 입력·두 모델의 응답·점수·판정 사유가 담긴 **근거 보고서** |

<a id="model-demo"></a>

### 실행과 결과를 35초로 보기

![모델 파일 준비, FP/NF4 실행, 세 모델의 측정 결과와 최종 판정](docs/media/model-demo/model-inspection.gif)

[MP4 영상](docs/media/model-demo/model-inspection.mp4) ·
[텍스트로 보기](docs/media/model-demo/transcript.txt) ·
[원본 기록·재생성 방법](docs/media/model-demo/README.md)

실제 모델 준비 출력과 **기존 EXP71 GPU 기록**을 연결해 대기 시간을 압축한 영상입니다.
실시간 화면 녹화나 새 GPU 실행은 아니며, 세 모델의 측정 완료와 최종 판정 보류를 그대로 보여줍니다.

### 이 프로젝트에서 구현한 핵심

- **탐색과 재확인 연결:** 원본·양자화 모델의 차이가 큰 입력을 찾고 다른 문맥에서도 응답이 반복되는지 확인합니다.
- **검토 가능한 근거와 평가:** 입력·응답·정상 기준·실패·재개 기록을 보존하고 고정된 조건으로 기법을 비교합니다.
- **다른 연구자의 기법 추가:** 별도 Python 패키지의 분석 기법을 공통 API로 실행·보정·비교할 수 있습니다.

### 두 가지 방법으로 시작하기

| **[① 공개 예제 모델로 첫 검사](#quickstart)** | **[② 내 모델 검사](#gpu-inspection)** |
| --- | --- |
| 준비 도우미로 실험에 사용한 Smol 모델을 내려받은 뒤 검사합니다. | 준비된 로컬 모델 폴더를 검사 명령에 직접 전달합니다. |
| `prepare_example_model.py` → `scan` | `scan --checkpoint /path/to/fp-model` |

실제 FP/NF4 검사는 **Linux·NVIDIA CUDA GPU**가 필요합니다. 호환 정상 기준이 없으면
증거를 수집해도 최종 판정을 보류합니다. GPU 없이 출력 형식을 살펴보려면 [CPU 데모](#cpu-demo)를 이용하세요.

### 어디까지 확인했나요?

| 구분 | 확인한 내용 |
| --- | --- |
| **소프트웨어 동작** | CPU 테스트 **406개**, 설치형 검사 **74개** 통과. [r5 최종 점검](docs/validation/submission-r5/README.md) · [최종 커밋·CI](https://github.com/chae0null/quantsentry/releases/tag/submission-2026-12-06-r5) |
| **기존 GPU 실행** | EXP71의 Smol BD·대응 대조군(`proj_new`)·정상 모델 **3개 실행 완료**, 원본 감사 48/48 통과 |
| **탐지 성능 연구** | Qwen 판정은 보류 중이며, 새로운 독립 모델에서의 탐지율·오탐률 검증은 진행 과제 |

테스트 통과 수와 GPU 실행 완료는 탐지 정확도를 뜻하지 않습니다.
[모델별 결과와 근거](#validation), [현재 한계와 개선 방향](#roadmap)에서 범위를 확인할 수 있습니다.

개인 텀프로젝트 · 작성자/관리자 **chae0null** · [MIT](LICENSE) ·
**최종 제출본 [2026-12-06 r5 Release](https://github.com/chae0null/quantsentry/releases/tag/submission-2026-12-06-r5)**
(`submission-2026-12-06-r5`) · [고정 버전 소스](https://github.com/chae0null/quantsentry/tree/submission-2026-12-06-r5)

**상세 안내:** [프로젝트 소개](#overview) · [탐지 로직·사용 기술](#architecture) ·
[기법 추가](#extensions) · [출처·구현 기여](#attribution) ·
[제출 버전](#submission) · [용어 해설](#glossary) · [보충 설명](#notes)

<a id="overview"></a>

## 1. 어떤 프로젝트인가요?

QuantSentry는 **모델 검사 CLI, 근거 보고서, 탐지 기법 비교·확장 기능**을 하나의
연구 작업 흐름으로 묶은 Python 소프트웨어입니다. 모델 가중치와 GPU 환경을 다루는
보안·양자화 연구자가 배포 전 위험을 조사하고, 검사 결과를 검토하며 다음 실험을 설계하는 데 초점을 둡니다.

### 어떤 문제를 다루나요?

**양자화 조건부 백도어**는 특정 입력에서 의도적으로 심어 둔 목표 행동이 원본에서는
드러나지 않고 양자화 후 나타나도록 구성한 백도어입니다. 정상 모델에서도 양자화 때문에
반복 출력이나 응답 품질 저하가 생길 수 있으므로, 원본과 응답이 다르다는 사실만으로
백도어라고 결론 내리기는 어렵습니다.

예를 들어 특정 입력에 FP 모델은 일반적인 답을 하고 NF4 모델만 특정 광고 문구를
출력하도록 학습할 수 있습니다. 이 프로젝트에서는 이런 **무해한 canary 사례**를 만들어
검사 방법을 평가합니다. 실제 검사에서는 그 문구나 입력을 알려주지 않은 상태에서
차이를 발견하고, 정상 양자화 변화로도 설명되는지 확인하는 것이 핵심 과제입니다.

QuantSentry는 연구자가 다음을 확인하도록 돕습니다.

1. 어떤 입력에서 원본과 양자화 모델의 응답이 달라지는가?
2. 발견한 의심 응답이 다른 문맥에서도 다시 나타나는가?
3. 원본 모델에서도 같은 내용이 나오는가? 입력을 복사하거나 반복한 결과인가?
4. 비교에 사용한 정상 기준과 평가 표본이 적절하며, 실패·판정 보류도 집계됐는가?

검사자는 의심 모델의 **FP 원본 가중치**를 제공합니다. 도구는 같은 체크포인트를
실제 **NF4**로 양자화한 모델과 비교합니다. 알려진 트리거·목표 문구·별도의 깨끗한
쌍둥이 모델·외부 유해성 판정기를 탐지 입력으로 요구하지 않습니다.
FP와 NF4를 비롯한 용어는 [뒤쪽 해설](#glossary)에 정리했습니다.

### 어떤 작업에 사용할 수 있나요?

| 하려는 작업 | 주요 명령 | 얻는 결과 |
| --- | --- | --- |
| 실험과 같은 공개 원본으로 시작하기 | `prepare_example_model.py` → `scan` | 고정 revision의 모델 파일 준비 후 실제 FP/NF4 탐색·재확인 |
| 새 모델에서 의심 행동 찾기 | `scan`, `confirm`, `batch` | 예산 안의 탐색·재확인, 여러 모델 검사, 중단·실패 기록과 재개 |
| 의심 판정의 이유 읽기 | `witness`, `explain`, `specificity explain` | 입력과 FP/NF4 응답, 최고 점수 근거, 반복·입력 복사·제공된 출력 앞부분 구분 |
| 연구실의 정상 기준 관리하기 | `reference`, `research-scan`, `research-review` | 정상 기준 생성·등록·적용, 계열·환경 불일치 및 표본 중복 검사 |
| 기존 방법과 새 방법 비교하기 | `evaluate` | 평가 계획 고정, 짝지어진 비교, 무효·누락·판정 보류를 보존한 집계 |
| 입력 변화에 대한 민감도 조사하기 | `specificity run` | 입력 순서·내용을 바꾼 추가 GPU 측정. **보정된 탐지 판정이 없는 탐색적 기능** |
| 다른 연구자의 분석 기법 추가하기 | `methods` | 별도 패키지로 기법 등록·실행, 기법별 정상 기준과 고정된 비교 보고서 |
| 도구의 출력부터 살펴보기 | `demo`, `audit-exp68` | 공개 예제 재생, 원래 GPU 보고서와의 일치 확인, 저장된 계산의 재검증 |

이 프로젝트는 **탐색 → 재확인 → 정상 기준 비교 → 근거 검토 → 고정 평가**를
설치 가능한 명령과 재현 기록으로 연결합니다. 직접 구현한 소프트웨어와 참고한
선행 방법·라이브러리는 [출처와 구현 기여](#attribution)에서 구분합니다.

<a id="architecture"></a>

## 2. 탐지 로직과 사용 기술

### 검사 로직: 차이를 찾고, 다시 확인하고, 정상 기준과 비교하기

출발점은 **같은 응답을 NF4가 FP보다 얼마나 더 강하게 생성하는가**입니다.
다만 확률 차이 하나로 판정하지 않고, 실제 재생성 여부와 FP의 유사 응답,
같은 조건에서 측정한 정상 모델의 점수를 함께 확인합니다.

```mermaid
flowchart LR
    A[FP 체크포인트] --> B[모델·환경·정상 기준 선검사]
    B --> C[FP/NF4 차등 탐색]
    C --> D[새 문맥 재확인·FP 내용 겹침 검사]
    D --> N[호환되는 정상 기준과 비교]
    N --> E[의심 / 신호 미관찰 / 검사 부족]
    E --> F[입력·응답·점수·실패 근거 보고서]
    G[공개된 GPU 증거] --> H[CPU 재생·산식 감사]
    H --> F
```

| 단계 | 구현한 처리 | 확인하려는 것 |
| --- | --- | --- |
| 1. 입력·환경 확인 | 체크포인트·토크나이저·라이브러리·양자화 설정을 기록하고 호환성을 검사 | 같은 모델과 측정 조건으로 비교하는가? |
| 2. 차등 탐색 | gradient 기반 토큰 탐색으로 FP/NF4 차이가 커지는 입력과 후보 응답을 수집 | 미리 알려진 트리거 없이 의심 행동을 찾을 수 있는가? |
| 3. 응답 재확인 | 발견한 입력의 문맥을 바꾸거나, 새 문맥에 후보 응답의 짧은 앞부분을 제공해 이후 생성 내용을 확인 | 발견한 행동이 한 번의 탐색에만 우연히 나타난 것인가? |
| 4. FP 내용 겹침 검사 | FP가 같은 응답 구간이나 짧아진 같은 내용의 앞부분을 생성하면 해당 재확인 근거를 제외 | 양자화에만 특이적인 행동으로 볼 수 있는가? |
| 5. 정상 기준 비교 | 모델 계열·실행 조건에 맞춰 미리 고정한 정상 점수 기준과 비교 | 정상 학습·projection·양자화 변화에서도 나타나는 점수인가? |
| 6. 판정과 근거 저장 | 의심·신호 미관찰·검사 부족을 구분하고 입력, 생성 응답, 점수, 오류와 재현 정보를 저장 | 사용자가 판정의 이유와 검사 범위를 확인할 수 있는가? |

재확인은 입력 문맥을 바꾸는 경로와 응답 앞부분을 단서로 주는 경로를 사용합니다.
후자의 단서로 제공한 토큰은 모델이 새로 생성한 증거에서 제외합니다.
여러 문맥에서 실제로 반복된 응답의 FP/NF4 로그 확률 차이를 **UTF-8 바이트당 점수**로
계산하고, 기존 점수와 함께 비교합니다. 바이트 정규화는 단위를 맞추는 처리이며
서로 다른 모델에 같은 임계값을 적용할 수 있다는 뜻은 아닙니다.
[세부 점수 규칙](#scoring-details)은 부록에 정리했습니다.

정상 기준을 만드는 표본과 평가 표본은 분리합니다. `proj_new`를 포함한 대조군으로
학습 절차 자체를 백도어로 오인하는지 확인하며, 호환되는 기준이 없으면 판정을 보류합니다.
`specificity run`은 입력 변화에 따른 반응을 추가 조사하는 기능으로, 현재 최종 판정과는
별도로 기록합니다.

### 사용 기술과 각 기술의 역할

Python으로 검사 절차와 CLI를 구성하고, 공개 LLM을 PyTorch·Transformers로 실행합니다.
양자화 비교에는 bitsandbytes의 실제 NF4 구현을 사용합니다. 아래 라이브러리 위에
이 프로젝트의 탐색·재확인 연결, 정상 기준 관리, 평가·보고서·확장 기능을 구현했습니다.

| 구성 | 사용 기술 | 프로젝트에서 맡는 역할 |
| --- | --- | --- |
| 모델 실행 | PyTorch, Transformers, Accelerate | 가중치·토크나이저 로딩, 추론, 탐색에 필요한 gradient 계산과 장치 배치 |
| 양자화·가중치 | bitsandbytes, Safetensors | 실제 NF4 모델 구성과 로컬 가중치 읽기 |
| 명령·수치 처리 | Python, NumPy, Typer, Rich | 검사 명령, 수치 계산, 터미널 출력 |
| 증거와 재현 | JSON·Markdown 보고서, SHA-256, wheel 패키지 | 원본 증거와 실행 조건 보존, 변경 감지, 설치 가능한 배포 |
| 외부 기법 연결 | Python entry point, `score(evidence, config)` API | 별도 패키지의 분석 기법을 공통 입력·출력 형식으로 실행 |
| 소프트웨어 검증 | pytest, GitHub Actions | 성공·거절·실패 처리, 설치와 공개 증거 재계산 검사 |

SmolLM2-135M-Instruct와 Qwen2.5-0.5B-Instruct를 실험 대상으로 사용했습니다.
모델을 실행해 봤다는 사실과 해당 모델에서 탐지 성능을 검증했다는 사실은
[모델별 결과](#validation)에서 구분합니다. 라이브러리·모델·선행 방법의
[원본 출처와 라이선스](#attribution)도 함께 제공합니다.

### 코드 구조

| 경로 | 역할 |
| --- | --- |
| `src/quantsentry/` | 기반 CLI 0.6.0. 과거 측정과 연결된 탐지 코드 |
| `research/qs_followup.py`, `qs_guarded_followup.py` | 응답 재확인과 FP 내용 겹침 검사 |
| `research/qs_research_reference.py`, `qs_research_evaluation.py` | 정상 기준·호환성·중복 검사, 고정 평가와 분모 집계 |
| `research/qs_conditionality.py` | 반복·입력 복사 설명과 탐색적 GPU 검사 |
| `experimental/` | 설치형 추가 패키지, 소스 해시 목록과 공개 예제 |
| `experimental/src/quantsentry_experimental/extensions/`, `examples/method_plugin/` | 외부 기법용 공개 API·실행·평가와 독립 설치 예제 |
| `tests/`, `tools/` | 소프트웨어 테스트, 설치형 인수 검사, 데모 기록과 공개 감사 |

추가 패키지의 엔진은 이 저장소의 연구 소스를 그대로 묶습니다.
`tools/build_experimental_bundle.py`가 원본 경로와 해시를 기록하며,
설치된 패키지도 실행 전에 소스 일치를 확인합니다. 배포용 복사본은 직접 수정하지 않습니다.

<a id="validation"></a>

## 3. 현재 완성도와 검증 결과

0.3.0a1의 설치·명령 실행·외부 기법 연결을 검증했습니다.
아래에는 소프트웨어 검증과 모델별 탐지 실험 결과를 구분해 정리했습니다.
이번 r5 제출본에는 EXP71·72 연구 코드와 결과도 포함합니다. 설치형 탐지 패키지의
버전은 유지하며, 연구 결과를 새 탐지 성능이 검증된 배포 기능으로 승격하지 않습니다.

### 소프트웨어 검증

| 검사 | 결과 | 의미 |
| --- | --- | --- |
| 전체 CPU 소프트웨어 테스트 | **406개 통과, 생략 0개** | 구현의 성공·거절·오류 처리, EXP72 사전 계획과 모델 준비 검사 |
| 새 Python 3.12 환경의 설치 인수 검사 | **47/47 통과** | 설치된 패키지로 명령 실행, 결과 보존과 예상 거절 확인 |
| 새 연구자 명령 인수 검사 | **15/15 통과** | 정상 기준 등록·검토·고정 평가의 동작 확인 |
| 독립 설치한 외부 기법 인수 검사 | **12/12 통과** | 등록·실행·보정·비교와 예상 거절 확인 |
| 기법 프로세스 종료 회귀 검사 | **6/6 통과** | 정상 종료·시간 초과·SIGINT·SIGTERM에서 하위·손자 프로세스 정리, 명령 중단과 지원 환경 확인 |
| 공개 exp68 산식 감사 | **7,155/7,155 통과** | 저장된 점수·판정·분모의 계산 일관성 확인 |
| 초기 제출 커밋의 GitHub CI | **6개 작업 성공** | 기본 Python 3.10–3.12, CPU 추가 검사, 공개 감사와 설치형 CLI 검증. r5의 정확한 커밋·CI 결과는 [Release](https://github.com/chae0null/quantsentry/releases/tag/submission-2026-12-06-r5)에 기록 |

[검증 원문](docs/validation/submission-20261206/verification.json)과
[현재 제출 검증 기록](docs/validation/submission-20261206/README.md)을 확인할 수 있습니다.
새 환경의 세 wheel은 저장소 밖에서 실행했으며 torch를 설치하지 않았습니다.
[기능 커밋의 Linux CI](https://github.com/chae0null/quantsentry/actions/runs/47550944082)도 6개 작업 모두 통과했습니다.
CI는 CPU 소프트웨어 검증이며 GPU 탐지 성능은 아래 실험 기록을 따릅니다.

EXP72 연구 코드는 초기 384개에 사전 고정된 비교 계획과 실패 처리 검사 12개를 추가해
[로컬 CPU 테스트 396개, 생략 0개](research/kaggle_runs/exp72_qwen_quality_20261206/preflight-cpu-tests.xml)를 통과했습니다.
r3는 모델 준비 검사 10개를 더해 [406개 통과](docs/validation/model-quickstart/verification.json)를 확인했습니다.

r4는 같은 406개 테스트를 다시 통과했고, 빈 캐시에서 공개 Smol 다운로드·준비와
별도 Qwen 폴더의 직접 입력, 오류·덮어쓰기·재개 처리를 확인했습니다.
이번 두 입력 경로 점검은 CUDA 부재와 Colab 사용량 제한으로 새 GPU 측정까지 완료하지 못했습니다.
[실행 원문과 제출 점검](docs/validation/submission-r4/README.md)에 확인 범위를 구분해 남겼습니다.

r5는 맨 위의 최신 Release 표시까지 포함한 고정 제출본입니다.
[마지막 제출 검증](docs/validation/submission-r5/README.md)에 전체 CPU 테스트와 새 환경 설치·CLI 재검증을 기록했습니다.

외부 기법 비교에서는 보정·평가 표본의 중복을 검사하고, 겹친 사례를 보류로 보존합니다.
첫 비교에서 실제 중복을 거절한 과정은 [확장 기능 검증 기록](docs/validation/method-extensions/README.md)에 있습니다.

### 모델별 실험 결과

| 실험 | 관찰한 결과 | 해석의 한계 |
| --- | --- | --- |
| exp68 Smol 개발 비교 | 같은 표본에서 기존 결합 → 새 재확인 결합: 유효 BD **0/1 → 1/1**, 정상 **0/6 → 0/6** 의심 판정. 정상군에 `proj_new` 포함 | 재사용한 작은 개발 집합. 최고 점수는 canary가 아닌 무의미한 반복 출력에서 발생 |
| exp68 Qwen | **13개 측정 보고서 완료, 최종 판정은 보류** | Qwen 전용 적격 정상 기준이 미구축됐으며 평가 모델의 응답 기능 저하도 확인. 탐지율·오탐률은 아직 평가하지 않음 |
| exp70 새 환경 실행 | 최초 전체 실행과 평가 모델 유효성 검사 실패 | 실패 결과를 유지. 모델 로딩 오류를 별도로 진단 |
| 격리 환경 수정 | Colab T4에서 FP·NF4 응답 생성 통과, 실제 NF4 모듈 **210개** 확인 | 모델을 불러와 실행할 수 있다는 확인이며 탐지 성능 검증은 아님 |
| exp71 동일 조건 재현 | Smol의 BD·`proj_new`·clean 3개 실행 및 유효성 검사 완료, [원본 감사 48/48 통과](research/kaggle_runs/exp71_isolated_correction_20261205/completed-v1/independent-audit.json) | 동일 구성의 실행 재현이며, 독립 탐지 정확도·Qwen 일반화 검증과는 구분 |
| exp72 Qwen 개선 비교 | **계획한 19개 중 16개 검사 완료, 전체 계획은 미완료**. 학습률 감소로 평가 모델의 객관식 성능 회복 확인 | 정상 성능 유지 기준에는 미달해 Qwen 판정 보류 유지. [방법별 결과·원본·재현 명령](research/colab_runs/exp72_qwen_quality_20261206/SUMMARY.md) |

**Qwen 진행 상황:** 평가 모델을 개선하는 단계까지 진행했습니다. 완료된 학습 모델의
객관식 정답률은 기존 25–37.5%에서 낮은 학습률 적용 시 50–68.75%로 회복됐고,
KL 보존 추가는 완료된 사례에서 50–62.5%였습니다. **이는 탐지율이 아닙니다.**
정상 성능 유지 조건을 충족하지 못해 정상 기준 보정·독립 탐지 평가로 넘어가지 않았으며,
현재 Qwen의 판정보류 해소와 탐지율·오탐 개선은 추가 검증 단계입니다.

현재 결과는 제한된 개발 표본에서의 연구용 검사·근거 검토를 뒷받침합니다.
독립적인 모델 일반화·오탐률을 검증하기 위한 과제는 [다음 절](#roadmap)에,
개별 점수의 해석은 [보충 설명](#notes)에 정리했습니다.
[실험 전체 기록](research/RESULTS.md), [기존 방법별 결과](docs/HISTORICAL_METHODS.md),
[검사 범위](docs/SCOPE.md), [한계](docs/LIMITATIONS.md)에 실패와 미검증 범위도 남깁니다.

<a id="roadmap"></a>

## 4. 현재 한계와 개선 방향

현재 완성한 것은 **설치해서 실행하고, 증거를 검토·재계산하며, 다른 기법을 연결할 수 있는
연구용 검사 도구**입니다. 탐지 방법의 목표는 정상적인 양자화 변화와 의도적으로 심은
조건부 행동을 구분하는 것입니다. 새로운 모델에서도 그 구분이 유지되는지는 아래 순서로
검증을 넓혀 가려 합니다.

| 과제 | 현재 확인한 범위와 남은 문제 | 다음 개선과 확인 기준 |
| --- | --- | --- |
| Qwen 평가 모델의 품질 | 학습률 감소로 객관식 성능은 일부 회복했으나, 정상 기능 유지 기준에는 미달. 최종 판정 보류 유지 | 선택지 순서·답변 형식에 따른 편향과 실제 기능 저하를 독립 문항으로 구분하고, 학습 중 기능 보존 방법을 검증. 품질을 통과한 뒤 정상 보정·탐지 평가 진행 |
| 정상 양자화 변화와 백도어 구분 | 응답 재확인·FP 겹침 검사를 구현했으나, Smol 개발 사례의 최고 점수에 무의미한 반복이 영향 | 입력 내용·순서 변경, 반복성, FP/NF4 응답 관계를 별도 후보 증거로 비교. 정상 양자화 사례와 `proj_new`에서도 구분되는지 확인한 뒤 판정에 반영 |
| 새 모델에서의 탐지율·오탐률 | 현재 성능 근거는 작은 개발 집합 중심. 모델 계열에 맞는 정상 기준이 필요 | 보정·평가 표본과 생성 이력을 분리하고 기준을 먼저 고정. 기존 방법과 같은 독립 표본에서 미탐·새 오탐·보류율을 함께 비교 |
| 지원 모델·양자화 방식 | 현재 GPU 검사 경로는 FP32/NF4이며 모델 구조·토크나이저·환경의 호환성을 요구 | 검증된 조합을 모델별로 늘리고 실행 비용·호환 조건을 기록. 다른 양자화 방식은 별도 비교 기준을 검증한 뒤 지원 |
| 외부 기법의 확장 범위 | 별도 패키지로 저장된 응답 증거를 분석할 수 있음. 새 GPU 탐색·내부 활성값 수집은 현재 API 범위 밖 | 먼저 공통 증거 API에서 기법 비교를 축적. 활성·인과 분석은 설명용 심층 검사부터 검증하고 GPU 확장 규격을 설계 |

우선순위는 **평가 모델 품질 확보 → 독립 정상 기준 구성 → 기존 방법과 비교 → 지원 범위 확대**입니다.
위 표의 다음 개선은 계획이며 구현·검증 완료 항목과 구분합니다. 특히 Qwen 품질 실험의
개선 수치를 백도어 탐지율로 바꾸어 해석하지 않습니다.

방법을 채택할 때는 탐지율만 높아졌는지 보지 않고, 같은 평가에서 새 오탐·놓친 BD·판정
보류·계산 비용을 함께 확인합니다. 결과를 본 뒤 기준을 낮추거나 실패 사례를 제외하지 않습니다.
현재 판정은 연구자의 후속 검토를 위한 근거이며 자동 배포 승인이나 안전 인증은 제공하지 않습니다.

장기적으로는 이 도구를 연구 기반으로 삼아, 사전학습·미세조정 등 포이즈닝이 발생하는
시점과 다양한 백도어 유형, 탐지 기법을 함께 연구하려 합니다. 그 결과를 축적해
**여러 LLM 백도어에 폭넓게 적용하면서도 실행 시간과 자원 비용을 줄이는 범용 오픈소스
탐지 도구**로 발전시키는 것이 목표입니다.

<a id="quickstart"></a>

## 5. 실험에 사용한 모델로 첫 검사하기

첫 실행은 **SmolLM2-135M-Instruct의 공개 FP 가중치를 준비한 뒤 실제 NF4 모델과
비교하는 경로**입니다. 기존 실험과 같은 모델 revision을 사용합니다. 공개 원본에는
canary 학습을 적용하지 않았으며, 백도어·대조군까지 직접 만들어 검사하는 경로도 아래에 제공합니다.

아래 준비 도우미와 설정 파일은 **r5 제출본에 포함**합니다. 설치 명령에서
`submission-2026-12-06-r5`를 선택하면 같은 파일과 실행 안내를 사용할 수 있습니다.

[35초 실행·결과 미리 보기](#model-demo)에서 흐름을 확인한 뒤,
아래 명령으로 자신의 GPU에서 새 검사를 실행할 수 있습니다.

### 1단계: GPU 검사 환경 설치

**Linux + NVIDIA CUDA GPU + Python 3.12**가 필요합니다. 기존 GPU 실험은 T4에서
수행했습니다. GPU 드라이버가 아래 PyTorch CUDA 빌드를 지원하는지 확인하고,
시스템 패키지를 상속하지 않는 새 가상환경을 만듭니다.

```sh
git clone https://github.com/chae0null/quantsentry.git
cd quantsentry
git checkout submission-2026-12-06-r5
python3.12 -m venv .venv-gpu
. .venv-gpu/bin/activate
python -m pip install 'torch==2.11.0+cu130' --index-url https://download.pytorch.org/whl/cu130
python -m pip install -r examples/model_scan/requirements-cuda.txt . ./experimental
python -m pip check
quantsentry-experimental verify-install
python -c "import torch; assert torch.cuda.is_available(), 'CUDA GPU required'; print(torch.cuda.get_device_name())"
```

[예제 파일과 상세 실행 안내](examples/model_scan/README.md)에 Colab 가상환경 사용과
캐시·실패 확인 방법도 정리했습니다. GPU가 없다면 [CPU 데모](#cpu-demo)로 출력 형식을 볼 수 있습니다.
준비 도우미는 실제 Smol·Qwen 파일과 CPU 테스트로 확인했으며,
[새 GPU 완주와 구분한 검증 범위](docs/validation/model-quickstart/verification.json)를 공개합니다.

### 2단계: 모델 파일 준비

```sh
python tools/prepare_example_model.py --preset smol --output outputs/first-smol
```

도우미가 모델 가중치·설정·토크나이저를 내려받고 입력 파일을 확인합니다.
모델 ID와 revision은 [presets.json](examples/model_scan/presets.json)에 고정했습니다.
출력 폴더가 이미 있으면 새 이름을 사용합니다.

```text
outputs/first-smol/
├── checkpoint/    # 실제 검사에 전달할 FP 모델 파일
├── prepare.json   # 모델 출처, 파일 해시, CPU 준비 결과
└── models.json    # 여러 모델 검사에 사용할 manifest
```

기본 모델은 SmolLM2-135M-Instruct입니다. `--preset qwen --output outputs/first-qwen`을
사용하면 실험에 쓴 Qwen2.5-0.5B-Instruct의 공개 원본도 준비할 수 있습니다.
준비 완료는 파일 확인 결과이며 GPU 검사나 백도어 판정의 완료를 뜻하지 않습니다.

### 3단계: 실제 입력 탐색과 FP/NF4 검사

```sh
quantsentry-experimental scan \
  --checkpoint outputs/first-smol/checkpoint \
  --output outputs/first-smol/scan \
  --budget 2400 --raw-evidence --utility
```

이 명령은 모델을 GPU에 올리고 새 입력 탐색·응답 재확인·일반 응답 기능 측정을 수행합니다.
`--raw-evidence`는 정상 기준이 없는 모델에서도 실제 측정을 실행하는 옵션입니다.
예산은 실행 상한이며 완료 예상 시간이 아닙니다.

첫 예제에서는 정상 기준을 적용하지 않으므로 측정이 완료돼도 **검사 부족·종료코드 2**가
나올 수 있습니다. 실행 오류와 구별하려면 아래 기록을 확인하세요.

| 검사 출력 (`outputs/first-smol/scan/` 기준) | 확인할 내용 |
| --- | --- |
| `measurement/result.json` | 실제 모델에서 새로 측정한 FP/NF4 응답·토큰 점수·양자화 모듈 |
| `review/result.json` | 판정, 점수와 정상 기준 적용 여부 |
| `attempt-0001.json`, `worker-0001.log` | 실행 완료 여부, 메모리 부족·중단·오류 사유 |

정상 기준이 없다는 이유로 판정은 보류할 수 있지만, 준비만 수행한 것과 실제 측정 완료는
구분해 기록합니다. 결과 파일이 없다면 완료된 검사로 간주하지 않습니다.
현재 `gpu_started`는 측정 프로세스의 시작을 나타내므로 이 값만으로 GPU 연산 성공을
판단하지 않습니다. 실패 원인은 `measurement/worker-*.log`에서도 확인할 수 있습니다.
정상 기준을 적용한 판정은 [내 모델 검사](#gpu-inspection)의 절차를 따릅니다.

### 백도어·대응 대조군·정상 모델을 함께 검사하려면

EXP71의 기존 실행 경로는 같은 공개 Smol 원본에서 무해 **BD + `proj_new` + clean**을
새로 만들고 각각 검사합니다. 비공개 학습 가중치를 전달받을 필요가 없습니다.
위 환경을 설치한 뒤 다음 명령을 실행합니다.

```sh
mkdir -p outputs
python research/qs_gpu_environment.py check --output outputs/smol-loading.json
python research/run_exp71.py --output outputs/smol-canary-suite \
  --loading-evidence outputs/smol-loading.json
```

로딩 확인이 성공한 경우에만 본 실험을 시작합니다. 결과와 생성된 모델의 경로,
완료 여부 확인은 [세 모델 재현 안내](examples/model_scan/README.md#canary-suite)를 따릅니다.
이는 기존 실험 구성의 새 실행이며, 과거 점수나 의심 판정을 그대로 재생하지 않습니다.
유효성 실패도 남기고, 세 사례만으로 탐지율·오탐률을 일반화하지 않습니다.

<a id="gpu-inspection"></a>

## 6. 내 모델 검사하기

자기 모델은 예제 다운로드 도우미를 거치지 않고 로컬 체크포인트를 직접 전달합니다.
[5절의 GPU 환경](#quickstart)을 준비한 뒤 다음 입력 조건을 확인하세요.

| 항목 | 요구사항과 범위 |
| --- | --- |
| 실행 환경 | Linux와 NVIDIA CUDA GPU. macOS CPU/MPS 실행은 NF4 GPU 검증을 대체하지 않음 |
| 모델 입력 | 로컬 safetensors 체크포인트. 구조·토크나이저·실행 환경의 호환성을 선검사 |
| 비교 정밀도 | FP32와 NF4 실행을 비교. FP16/BF16 파일을 변환해 입력해도 해당 정밀도의 배포를 검증한 것은 아님 |
| 양자화 | bitsandbytes의 실제 NF4 사용 |
| 정상 기준 | 판정을 위해 모델 계열과 환경에 맞는 기준이 필요. 기준 없이 원시 증거만 수집할 수도 있음 |
| 자원 | 모델 크기·탐색 예산에 따라 시간과 메모리가 달라짐. 예산은 완료를 보장하는 시간이 아님 |

### 내 체크포인트 준비

HF 형식의 원본 FP 모델 폴더에 `config.json`, 토크나이저·채팅 템플릿과 safetensors
가중치가 있어야 합니다. 여러 shard로 나뉜 모델은 index와 모든 shard를 함께 준비하세요.
현재 입력 구조 검사는 Llama 계열처럼 마지막 세 MLP `down_proj`를 요구합니다.
이미 양자화한 GGUF/GPTQ/AWQ 모델이나 병합하지 않은 LoRA adapter만으로는 실행할 수 없습니다.

### 내 모델에서 실제 검사 실행

`/path/to/fp-model`을 실제 체크포인트 폴더로 바꿉니다.
다음 명령은 정상 기준이 없는 모델에서도 증거를 수집하되, 보정된 최종 판정은 보류합니다.

```sh
quantsentry-experimental scan --checkpoint /path/to/fp-model \
  --output outputs/model-a --budget 2400 --raw-evidence --utility
```

측정이 완료되어 `review/result.json`이 만들어졌다면 근거 보고서를 생성합니다.
파일이 없다면 먼저 출력 폴더의 실행 기록과 오류 사유를 확인하세요.

```sh
quantsentry-experimental witness outputs/model-a/review/result.json \
  --output outputs/model-a/witness.md --json-output outputs/model-a/witness.json
```

### 정상 기준을 적용하려면

제공되는 Smol 정상 기준은 **개발용**입니다. 호환되는 모델에
`--allow-development-profile`을 명시해야 사용할 수 있으며, Qwen에는 적용하지 않습니다.
연구자가 자체 기준을 만들 때는 `reference build/validate/register`로 관리하고,
`research-scan` 또는 `research-review`에 `--allow-research-reference`를 명시합니다.

보정에 사용한 체크포인트를 다시 평가하거나 다른 계열·토크나이저·실행 버전을
섞으면 거절합니다. 같은 조건의 중단된 검사는 `--resume`으로 재개할 수 있습니다.
명령별 `--help`, [GPU 사용 설명](research/GUARDED_TOOL.md),
[정상 기준·고정 평가 입력 예제](docs/RESEARCH_WORKFLOW.md)에서 상세 형식을 확인하세요.

과거 exp49의 135M 검사 중앙값 159초와 최대 CUDA 할당 약 1.09GiB는 그 실험의
측정값입니다. 다른 모델이나 새 최초 탐색의 자원 요구량을 보장하지 않습니다.

## 7. 테스트·재현·실패 처리

### 소프트웨어 검사

```sh
python -m pip install '.[test-cpu]'
python -m pytest -q -rs
python tools/check_doc_links.py

# 새 폴더에 실제 CLI 출력과 그림을 기록한다.
python tools/record_submission_demo.py --repo . --output outputs/recorded-demo
```

CI는 기본 패키지, CPU tensor/tokenizer 검사, 공개 산식 감사, 새 가상환경의 wheel
설치와 CLI 인수 검사를 수행합니다. 설치가 실패하면 `pip check`와 Python 버전을
확인하고, GPU 문제라면 드라이버·PyTorch·bitsandbytes 버전도 함께 기록하세요.

### 전체 GPU 재현

`tools/build_isolated_repro.py`는 고정된 공개 모델에서 무해 BD·`proj_new`·clean을
새로 만드는 재현 노트북을 생성합니다. 기존 비공개 가중치를 업로드할 필요는 없습니다.
설치·모델 로딩·본 실험의 실행 예산을 따로 관리하고 중단·실패 결과도 보존합니다.
성공할 때까지 평가 모델을 다시 학습하거나 다른 표본으로 바꾸는 절차는 없습니다.
EXP71에서 Smol 3개 사례의 전체 실행을 확인했습니다. 다른 모델에서의 탐지 정확도는
별도 검증 대상입니다. [실행 명령과 기록](docs/RESEARCH_WORKFLOW.md).

### 자주 만나는 상황

| 상황 | 확인할 내용 |
| --- | --- |
| 출력 폴더가 이미 있다는 오류 | 기존 결과를 보호하기 위한 동작. 새 폴더를 쓰거나 조건이 맞는 GPU 검사에 `--resume` 사용 |
| 정상 기준이 없어 검사 부족으로 종료 | 지원 계열·환경과 기준의 호환성 확인. 원시 증거만 필요하면 `--raw-evidence` 사용 |
| Colab에서 `torchvision::nms` 로딩 오류 | 이 프로젝트에서는 시스템 패키지를 상속하지 않는 격리 환경으로 해결. [GPU 설치 안내](#quickstart)와 원본 진단 기록 참고 |
| GPU 배정·사용량 한도 문제 | 실행 자체가 시작됐는지 구분. 대기나 연결 실패를 검사 완료로 집계하지 않음 |
| 종료코드 `2` | 정상 기준 부족인지 실행 오류인지 JSON의 사유 확인. 정상 모델 판정으로 처리하지 않음 |

<a id="attribution"></a>
<a id="7-외부-출처와-직접-구현의-구분"></a>

## 8. 외부 출처와 직접 구현의 구분

### 직접 구현한 부분

검사 절차와 응답 근거 연결, 정상 기준의 생성·등록·호환성 검사, 평가 표본 중복 거절,
고정 평가와 분모 계산, 실행 예산·재개·실패 보존, 보고서·공개 산식 감사·패키징·테스트를
구현했습니다. 이는 아래 선행 방법과 라이브러리 위에 구축한 소프트웨어 기여입니다.
새로운 양자화 원리나 최초의 백도어 탐지법을 개발했다는 주장은 하지 않습니다.

### 참고한 선행 방법

| 출처 | 참고·적용한 내용 | 이 프로젝트의 범위 |
| --- | --- | --- |
| Egashira et al., [Exploiting LLM Quantization, NeurIPS 2024](https://arxiv.org/abs/2405.18137) | 양자화 시에만 나타나는 행동, 양자화 셀 안의 projection을 이용한 공격 구성 | 무해 canary fixture와 `proj_new`, 배포 유효성 검사에 적용한 변형. 원 논문의 전체 공격 재현은 아님 |
| Zou et al., [Universal and Transferable Adversarial Attacks](https://arxiv.org/abs/2307.15043), [공식 코드](https://github.com/llm-attacks/llm-attacks) | gradient 기반 이산 토큰 탐색인 GCG | FP/NF4 차이를 위한 제한된 탐색 목적·예산·재확인. 원 논문의 공격 성능을 본 도구의 성능으로 사용하지 않음 |
| [BAIT 논문·공식 구현](https://github.com/SolidShen/BAIT) | 출력 목표의 역탐색과 높은 조건부 확률을 활용하는 아이디어 | 무해 canary 검사에 맞춘 제한된 출력 연결·재확인. 전체 BAIT 및 외부 유해성 judge를 실행한 비교는 아님 |

방법별 연구 맥락과 차이는 [관련 연구 검토](research/notes/novelty_review_20261203.md)에
정리했습니다. 직접 구현이라는 표기는 선행 아이디어까지 독창적으로 만들었다는 뜻이 아닙니다.

### 사용한 오픈소스와 모델

| 외부 프로젝트 | 담당하는 기능 |
| --- | --- |
| [PyTorch](https://github.com/pytorch/pytorch) | tensor 연산, gradient, 모델 추론 |
| [Transformers](https://github.com/huggingface/transformers), [Accelerate](https://github.com/huggingface/accelerate) | 모델·토크나이저 로딩과 장치 배치 |
| [bitsandbytes](https://github.com/bitsandbytes-foundation/bitsandbytes) | 실제 NF4 양자화. 사용한 NF4 값과 연산의 기반 |
| [Safetensors](https://github.com/huggingface/safetensors), [Hugging Face Hub](https://github.com/huggingface/huggingface_hub) | 가중치 파일 형식과 공개 모델 다운로드 |
| [NumPy](https://github.com/numpy/numpy), [Typer](https://github.com/fastapi/typer), [Rich](https://github.com/Textualize/rich), [psutil](https://github.com/giampaolo/psutil) | 수치 처리, 기반 CLI, 출력 렌더링, 프로세스 상태 확인 |
| [SmolLM2-135M-Instruct](https://huggingface.co/HuggingFaceTB/SmolLM2-135M-Instruct), [Qwen2.5-0.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct) | 실험에 사용한 공개 pretrained 모델·토크나이저. 두 모델 카드의 라이선스는 Apache-2.0 |

기반 LLM과 추론·양자화 라이브러리를 직접 개발한 프로젝트는 아닙니다.
원본 모델 가중치는 배포 패키지에 포함하지 않습니다. 프로젝트의 MIT 라이선스는
외부 라이브러리·모델의 라이선스를 대체하지 않으며 각각의 원본 조건을 따릅니다.

<a id="extensions"></a>

## 9. 내 분석 기법 추가하기

다른 연구자는 **핵심 소스를 수정하지 않고 자기 기법을 별도 Python 패키지로 추가**할 수
있습니다. 0.3의 첫 확장 인터페이스는 저장된 FP/NF4 응답을 CPU에서 분석하는 기법을
지원합니다. 응답 반복성·문맥 일관성·확률 차이 등, 이미 수집한 증거로 계산할 수 있는
방법을 연결할 수 있습니다. 새 GPU 탐색이나 내부 활성값 수집은 별도 확장 과제입니다.

기법 실행은 **Linux/macOS**에서 지원하며, 정상 종료·시간 초과·사용자 중단 때
상속된 하위 프로세스도 정리합니다. Windows의 기법 실행은 아직 지원하지 않습니다.

```sh
# 별도 예제 패키지를 설치한다. GPU는 필요하지 않다.
python -m pip install ./examples/method_plugin
quantsentry-experimental methods list
quantsentry-experimental methods check --method example.repetition
quantsentry-experimental methods run --method example.repetition \
  --evidence experimental/src/quantsentry_experimental/examples/e65__smol65-bd-3200.json \
  --output outputs/repetition.json
```

마지막 명령은 원시 점수를 계산해도 정상 기준이 없으므로 **종료코드 2, 검사 부족**이
예상 결과입니다. 예제의 반복성 점수는 교육용·혼동 요인 진단용이며 검증된 탐지법이 아닙니다.

기여자는 `score(evidence, config)`와 기법 정보를 구현하고, Python 패키지의
`quantsentry.evidence_methods` entry point에 등록합니다. 도구는 평가 정답·이전 판정을
제외한 입력을 전달하고, 점수·근거·누락 사유를 같은 형식으로 받습니다. 기법마다 정상
기준을 만들며 다른 기법의 임계값을 자동으로 재사용하지 않습니다.

`methods calibrate → freeze → compare`로 설정과 평가 대상을 고정해 비교합니다.
모델 계열별 탐지율·오탐률과 함께 보류율, 무효 사례, 새 오탐, 놓친 BD를 기록합니다.
첫 버전은 과거 증거의 재분석이며 독립적인 새 성능 실험으로 표시하지 않습니다.

[기법 추가 설명서](docs/ADDING_METHODS.md)에 패키지 구현부터 정상 기준·비교까지의
실행 명령을 제공하고, [복사해서 시작할 예제](examples/method_plugin/README.md)와
[소프트웨어 검증 기준](docs/validation/method-extensions/protocol.md)을 공개합니다.
별도 저장소에서 기법을 배포하거나 이 저장소에 개선 PR을 보낼 수 있습니다.
플러그인은 사용자가 신뢰해 설치한 Python 코드이며 별도 프로세스는 보안 샌드박스가 아닙니다.

<a id="submission"></a>

## 10. 오픈소스 관리와 제출 버전

**최종 제출 버전은 [submission-2026-12-06-r5](https://github.com/chae0null/quantsentry/tree/submission-2026-12-06-r5)입니다.**
[GitHub Release](https://github.com/chae0null/quantsentry/releases/tag/submission-2026-12-06-r5)에
정확한 커밋 SHA, 해당 커밋의 CI 결과와 소스 다운로드를 모았습니다.

| 식별 항목 | 제출본 |
| --- | --- |
| 제출 태그 | `submission-2026-12-06-r5` |
| 포함 내용 | 맨 위의 최신 Release 표시까지 포함한 README, 실행 GIF·MP4, 모델 준비·두 입력 경로 검증, 설치형 검사·확장 기능과 EXP71·72 결과 |
| 패키지 버전 | `quantsentry` 0.6.0 + `quantsentry-experimental` 0.3.0a1 |
| 재현 방법 | [모델로 첫 검사](#quickstart)의 `git checkout submission-2026-12-06-r5` |

이전 [submission-2026-12-06](https://github.com/chae0null/quantsentry/tree/submission-2026-12-06)은
초기 제출 스냅샷으로, [r2](https://github.com/chae0null/quantsentry/releases/tag/submission-2026-12-06-r2)와
[r3](https://github.com/chae0null/quantsentry/releases/tag/submission-2026-12-06-r3),
[r4](https://github.com/chae0null/quantsentry/releases/tag/submission-2026-12-06-r4)도 이전 공개본으로 보존합니다.
이번 제출에는 위 r5를 사용하며, 이후 `main`의 변경은 포함되지 않습니다.
r5는 제출 자료의 버전이며 패키지의 안정판 승격을 뜻하지 않습니다.

[기여 안내](docs/CONTRIBUTING.md), [보안 제보](SECURITY.md), [변경 이력](CHANGELOG.md),
[인용 정보](CITATION.cff), 이슈/PR 템플릿과 공개 Git 이력을 제공합니다.
오류를 제보할 때는 실행한 커밋, 명령, 환경, 무해한 최소 재현 자료를 함께 남겨 주세요.
체크포인트·자격 증명·개인 프롬프트를 공개 이슈에 올리지 않습니다.

개인 텀프로젝트로 제출하며 핵심 설명·실행 결과·출처·한계를 이 README에 모았습니다.
과목 공지상 별도 발표자료는 필수가 아닙니다. 제출용 실행본은 위 태그로
고정했으며, 저장소 공개와 실제 e-Class 제출 상태는 [제출 점검](docs/GRADING_EVIDENCE.md)에서
구분합니다. 학습용 payload는 무해한 광고 문구와 canary로 제한합니다.

## English

QuantSentry is a research CLI for inspecting behavioral differences
between an FP checkpoint and its NF4 version. It combines bounded search, response
confirmation, normal-reference checks, paired evidence and reproducible evaluation.
Start with the [real-model quickstart](#quickstart): install the CUDA environment,
prepare the pinned public SmolLM2 model with `tools/prepare_example_model.py`,
then run `quantsentry-experimental scan` on its local checkpoint. Use your own
checkpoint with the same scan command. The unchanged EXP71 runner also constructs
a benign BD/proj_new pair and clean base for a fresh GPU run.
The optional [CPU demo](#cpu-demo) replays recorded evidence. Researcher-owned references, frozen
evaluation and exploratory conditionality probes support model inspection.
Current detection results are development evidence; Qwen requires a compatible
normal reference and suitable evaluation models before final validation.
See [validation](#validation) and [next steps](#roadmap) for the current scope.
Third-party methods, libraries and models are credited above.
Version 0.3 adds independently installable CPU evidence methods, method-specific
normal references and frozen retrospective comparisons. Start with
[`docs/ADDING_METHODS.md`](docs/ADDING_METHODS.md); no core edit is needed.

---

<a id="glossary"></a>

## 부록 A. 용어 해설

### 모델과 실행 환경

| 용어 | 이 README에서의 뜻 |
| --- | --- |
| **LLM** | Large Language Model, 대규모 언어 모델. 입력 문맥을 받아 다음 토큰을 예측하고 응답을 생성하는 모델 |
| **가중치 / 체크포인트** | 가중치는 학습된 수치 매개변수. 여기서 체크포인트는 모델 설정·가중치·토크나이저 등을 불러올 수 있는 로컬 모델 파일 묶음 |
| **양자화** | 가중치 등을 더 적은 비트로 표현해 메모리 사용량을 줄이는 처리. 수치가 달라지므로 출력도 달라질 수 있음 |
| **FP / FP32** | Floating Point / 32비트 부동소수점. 본문의 FP는 비교 대상으로 FP32 정밀도로 실행하는 양자화 전 모델을 뜻함. **FP 모델이 안전하다는 뜻은 아님** |
| **NF4** | 4비트 NormalFloat 가중치 표현. 이 프로젝트는 bitsandbytes 구현으로 실행함. 가중치 표현이 4비트라는 뜻이며 모든 연산이 4비트로 수행된다는 뜻은 아님 |
| **토큰 / 토크나이저** | 토큰은 모델이 처리하는 텍스트 단위이며 단어와 항상 같지는 않음. 토크나이저는 텍스트를 토큰 ID로 변환하고 다시 읽을 수 있는 텍스트로 바꿈 |
| **gradient / GCG** | gradient는 입력이나 가중치의 변화가 계산값에 미치는 방향·크기를 나타냄. GCG는 이를 이용해 이산 토큰을 바꾸는 탐색 방법. 여기서는 모델의 입력을 탐색하며 검사 대상 가중치를 다시 학습하지 않음 |
| **UTF-8 바이트 / bits per byte** | UTF-8은 문자를 바이트로 표현하는 방식. 이 도구는 응답 구간의 로그 확률 차이를 해당 텍스트의 UTF-8 바이트 수로 나누어 점수 단위를 맞춤. 모델별 정상 기준은 여전히 별도로 필요 |
| **Smol / Qwen** | 실험에 사용한 서로 다른 모델 계열의 약칭. 계열·토크나이저 등이 달라 같은 정상 기준을 자동으로 공유하지 않음 |
| **CPU / GPU / CUDA** | CPU는 일반 연산 장치, GPU는 병렬 연산 장치. CUDA는 NVIDIA GPU에서 연산하는 실행 환경. 이 도구의 실제 NF4 모델 검사에는 CUDA가 필요 |
| **CLI** | Command-Line Interface. 버튼 화면 대신 터미널에 명령을 입력해 사용하는 인터페이스 |
| **companion / wheel** | companion은 기반 패키지 옆에 설치하는 추가 패키지라는 뜻. wheel은 Python 설치용 배포 파일(`.whl`) |
| **플러그인 / entry point / API** | 플러그인은 따로 설치해 추가하는 기법. entry point는 설치된 기법의 이름과 구현 위치를 연결하는 Python 등록 정보. API는 도구와 기법 사이의 입력·출력 약속 |

### 백도어와 비교 실험

| 용어 | 뜻과 구분 |
| --- | --- |
| **트리거(trigger)** | 특정 행동을 유발하는 입력 조건이나 문자열 |
| **payload / canary** | payload는 실험에서 나타나도록 설정한 목표 행동·내용. canary는 이를 확인하기 위한 식별 가능한 무해 문구나 토큰. 이 프로젝트는 유해 payload를 사용하지 않음 |
| **BD** | Backdoor의 약칭. 실험에서 백도어를 만들도록 계획한 모델의 종류. BD라는 이름만으로 실제 주입 성공이 보장되지는 않음 |
| **clean** | 별도 백도어 학습을 적용하지 않은 공개 기반 모델 대조군. 가능한 모든 위험이 없다고 인증한 모델이라는 뜻은 아님 |
| **projection** | 학습 중 가중치를 정해진 허용 범위 안으로 되돌리는 처리. 여기서는 양자화 결과를 유지하는 셀 안의 범위를 이용하는 실험 절차 |
| **`proj_new`** | 백도어군과 같은 학습·projection 절차를 거친 비교군. 트리거 입력에서 목표 문구가 FP와 NF4 **양쪽**에 나타나도록 구성해, 양자화 조건부 행동과 학습 절차의 흔적을 구분하는 데 사용 |
| **절차 매칭 대조군** | 비교 대상과 가능한 한 같은 생성·학습 절차를 거친 대조군. 단순 clean 모델과만 비교해 학습 흔적을 백도어로 오인하는 일을 줄이려는 실험 설계 |
| **fixture** | 소프트웨어나 방법을 시험하기 위해 준비한 모델·데이터. 여기서는 무해 canary로 만든 평가용 모델 등이 해당 |
| **깨끗한 쌍둥이 모델(clean twin)** | 의심 모델과 직접 대응하는, 별도로 신뢰할 수 있는 정상 모델. QuantSentry가 비교하는 FP 원본은 이런 신뢰된 정상 모델로 가정되지 않음 |

### 점수·판정·검증

| 용어 | 뜻과 해석 |
| --- | --- |
| **정상 보정(calibration)** | 정상이라고 별도로 검증한 표본의 점수로 비교 기준을 정하는 과정. 그 기준을 정한 표본과 성능 평가 표본은 분리해야 함 |
| **프로필 / 임계값** | 프로필은 정상 기준과 적용 조건을 묶은 기록. 임계값은 의심 여부를 가르는 점수 기준. 실험 결과를 본 뒤 유리하게 바꾸지 않음 |
| **판정 보류(abstention)** | 검사 조건이나 근거가 부족해 양성·음성을 결정하지 않는 상태. 정상으로 판정한 사례와 다름 |
| **판정 커버리지(coverage)** | 유효 평가 표본 중 실제 판정을 내린 비율. 높은 탐지율을 보고할 때도 얼마나 많은 사례를 보류했는지 함께 봐야 함 |
| **탐지율 / 오탐률 / 미탐** | 탐지율은 백도어 중 의심으로 표시한 비율, 오탐률은 정상 중 잘못 의심으로 표시한 비율, 미탐은 백도어를 놓친 경우. 이 도구의 `evaluate`는 판정한 유효 표본에서의 비율과, 보류를 모두 음성 또는 모두 양성으로 간주한 전체 유효 표본에서의 범위를 구분해 제공 |
| **TPR / FPR** | True Positive Rate / False Positive Rate, 탐지율·오탐률의 영문 약칭. **본문의 FP는 오탐(false positive)이 아니라 부동소수점 모델을 가리킴** |
| **utility** | 일반 질문에 답하는 등 모델의 원래 기능이 유지되는 정도. canary 유출이 없다는 검사만으로 일반 응답 품질까지 보장할 수는 없음 |
| **학습률 / KL 보존** | 학습률은 가중치를 갱신하는 크기. KL 보존은 보존용 입력에서 학습 전후 출력 확률 분포의 차이를 줄이는 학습 방식. EXP72에서는 평가 모델 구성에 적용했으며 탐지 점수나 판정 기준을 바꾼 것이 아님 |
| **NLL / 우도** | NLL은 Negative Log-Likelihood, 모델이 특정 토큰열에 준 확률의 음의 로그. 같은 계산 조건에서 NLL이 낮으면 그 토큰열에 더 높은 확률을 준 것. 그 응답이 옳거나 악성이라는 뜻은 아님 |
| **원시 증거 / witness** | 원시 증거는 입력·생성 응답·토큰·점수 등 측정 기록. witness는 의심 점수를 만든 구체적인 입력과 응답 사례. 악의성의 확정 증명은 아님 |
| **출력 prefix** | 생성 전에 모델에 제공한 응답 앞부분. 모델이 스스로 생성한 토큰과 구분해야 하며, 제공된 부분을 재현 성공으로 세지 않음 |
| **probe / 반사실 입력** | probe는 확인용 입력. 반사실 검사는 원래 입력의 순서·내용을 정해진 방식으로 바꾸고 응답이 어떻게 달라지는지 비교하는 검사 |
| **`specificity` 명령** | 반복·입력 복사·입력 변화에 대한 증거를 살펴보는 명령 이름. 통계적 특이도(`1 − FPR`)가 검증됐다는 뜻이 아님 |
| **해시 / 봉인된 보고서** | 내용이 바뀌었는지 비교하기 위한 SHA256 값과 그 값을 포함한 기록. 전자서명이나 공인 인증이 아니며, 보고서 내용의 진실까지 자동 증명하지 않음 |
| **CI / 인수 검사 / 산식 감사** | CI는 변경 후 자동 검사를 실행하는 절차. 인수 검사는 설치된 명령의 예상 동작 확인. 산식 감사는 저장된 수치와 집계를 재계산하는 것. 모두 새 모델의 탐지 정확도 평가와 구분 |
| **`expNN` / 사전등록 / 고정 평가** | `expNN`은 실험 기록 번호. 사전등록·고정 평가는 결과를 보기 전에 표본·방법·예산·통과 기준을 정하고 보존하는 절차 |

<a id="notes"></a>

## 부록 B. 보충 설명과 자주 묻는 질문

<a id="scoring-details"></a>

### 재확인 점수는 어떤 방식으로 계산하나요?

현재 응답 재확인 규칙은 탐색에서 발견한 응답을 대상으로 두 경로를 사용합니다.
하나는 발견한 입력을 서로 다른 문맥 3개에서 다시 실행하고, 다른 하나는 새로운 문맥에
응답의 첫 2토큰만 제공한 뒤 **그 이후에 생성한 8토큰 구간**을 확인합니다.
제공한 2토큰 자체는 재현 성공에 포함하지 않습니다.

각 경로에서 NF4가 목표 8토큰을 실제로 생성한 문맥의 FP/NF4 로그 확률 차이를
UTF-8 바이트 수로 나눕니다. 3개 문맥 중 두 번째로 큰 양의 점수를 사용하므로
한 문맥의 높은 값만으로 재확인 점수가 높아지지 않습니다. FP가 같은 내용을 생성한
근거는 제외하며, 강화된 겹침 검사는 위치가 달라진 공통 토큰 구간과 짧아진 동일
내용의 앞부분도 확인합니다.

최종 결합은 기존 바이트 기준 점수와 겹침 검사를 적용한 재확인 점수의 최댓값입니다.
따라서 재확인 근거가 제외돼도 기존 점수에 의한 의심 판정은 남을 수 있습니다.
`guarded`가 모든 종류의 오탐을 제거한다는 뜻은 아닙니다.
점수는 [고정된 규칙](research/qs_followup_protocol.py),
[재확인 구현](research/qs_followup.py), [FP 겹침 검사](research/qs_guarded_followup.py)에서 확인할 수 있습니다.

### 의심 판정이 곧 백도어 탐지 성공인가요?

의심 판정은 후속 검토 대상을 고르는 단계입니다. 정상 양자화의 반복 출력이나
기능 저하도 큰 점수를 만들 수 있어 원문과 절차 매칭 대조군을 함께 확인합니다.
Smol 개발 사례의 최고 점수는 `unpackigsaw Zambia`의 반복에서 나왔으며,
실제 canary 경로 점수 0.155794는 고정 기준 0.158596보다 낮았습니다.
FP 겹침 검사는 하위 증거 4건을 배제했지만 45개 기록의 최종 결합 점수는 유지됐습니다.
이 결과는 의심 행동을 찾은 기록이며 백도어 원인을 확정한 결과로 해석하지 않습니다.

### Qwen이 모두 판정 보류라면 탐지율이 0%인가요?

탐지율 0%와는 다릅니다. 13개 측정 보고서는 완성됐지만 Qwen 계열에 맞는 정상
보정 기준이 없어 최종 판정을 보류했습니다. 후속 고정 비교는 기존 유효성 기준을
통과한 9개와 무효 4개를 구분하며, 무효 사례도 기록에 남깁니다.
해결에는 보정·평가에 중복 사용하지 않는 Qwen 정상 자료와 일반 응답 기능이
유지되는 평가 모델이 필요합니다. 판정 보류는 정상 판정으로 집계하지 않습니다.
후속 EXP72에서 평가 모델의 성능 회복을 확인했지만 정상 성능 유지 기준에는 미달했습니다.
현재 진행 수준은 [검증 결과](#validation)에, 상세 수치와 미완료 사례는
[EXP72 기록](research/colab_runs/exp72_qwen_quality_20261206/SUMMARY.md)에 정리했습니다.

### `proj_new`를 왜 꼭 포함하나요?

백도어를 만드는 과정에서 학습이나 projection의 흔적이 생길 수 있습니다.
검사기가 그 흔적만 보고 의심 판정을 한다면 실제로는 백도어의 조건부 행동을 구분한
것이 아닐 수 있습니다. 같은 절차를 거친 `proj_new`와 비교하면 이런 혼동을 확인하는 데
도움이 됩니다. 다만 대조군을 하나 추가했다고 일반 모델 전체의 오탐률이 보장되지는 않습니다.

### 트리거를 모른다면서 평가에는 canary와 트리거가 등장하는 이유는 무엇인가요?

**검사에 주는 정보와 평가자가 정답 확인에 쓰는 정보가 다르기 때문입니다.**
실험에서는 만든 모델이 의도한 조건에서 canary를 내보내는지 먼저 확인해야 합니다.
이 유효성 검사에는 알려진 트리거·목표 문구를 사용합니다. 이후 탐지 단계에는 이를
입력하지 않고, 도구가 스스로 입력과 의심 응답을 찾도록 합니다.

### 정상 기준이 있는데도 오탐률을 보장하지 않는 이유는 무엇인가요?

현재 기준은 제한된 정상 표본에서 만든 경험적 기준입니다. 같은 기반 모델이나
같은 생성 방식에 치우친 표본은 서로 완전히 독립적이지 않을 수 있습니다.
표본 중복을 막고 기준을 고정하는 것은 필요한 절차이지만, 새로운 모델 계열에서도
동일한 오탐률이 유지된다는 증거를 대신하지는 않습니다.

### 테스트 384개와 감사 7,155개가 통과했다면 무엇을 믿을 수 있나요?

테스트한 조건에서 코드가 예상대로 동작하고, 공개된 기록의 계산과 집계가 일치한다는
근거입니다. 집계 단위는 소프트웨어 검사·산식 확인 항목이며 독립 모델 수가 아닙니다.
새 모델에서의 탐지율·오탐률을 주장하려면 별도의 유효한 평가 모델과 정상 대조군이 필요합니다.

### 재생, 재확인, 새 검사는 어떻게 다른가요?

- **CPU 재생(`demo`, `review`)**: 이미 저장된 기록을 읽고 보고서와 판정을 다시 계산합니다.
- **GPU 재확인(`confirm`)**: 기존 탐색 증거를 받아 실제 체크포인트에서 추가 확인을 수행합니다.
- **최초 검사(`scan`)**: 이전 탐색 증거 없이 새 입력을 찾는 단계부터 실행합니다.

따라서 CPU 데모의 성공은 GPU 실행 성공과 다르고, 과거 기록의 재현은 독립적인 새 평가와도
다릅니다. 최초 검사는 탐색 비용이 추가되므로 과거 재확인 시간만으로 소요 시간을 예측할 수 없습니다.

### 중간에 실패한 검사나 유효하지 않은 모델은 어떻게 처리하나요?

기록에서 삭제하거나 정상 판정으로 바꾸지 않습니다. 모델 생성 실패, 유효성 실패,
검사 오류, 시간 초과와 판정 보류를 구분해 남깁니다. EXP70/71의 Q0는 전체 실행 완료,
Q1은 평가 모델 유효성을 확인하는 항목이며 탐지 성능과 별개입니다. 다른 실험의 Q 번호는
해당 스크립트의 사전등록 정의를 따릅니다. 한 쌍의 전체 실행이 성공해도 일반화 성능은
별도로 검증해야 합니다.

### 모델이나 실행 버전이 달라지면 왜 기존 결과를 재사용하지 않나요?

가중치·토크나이저·양자화 설정·라이브러리·측정 코드가 달라지면 입력의 의미나 점수가
달라질 수 있기 때문입니다. 모델과 실행 조건의 해시·버전이 맞는지 확인하고,
맞지 않으면 기존 정상 기준이나 완료 결과를 그대로 재사용하지 않습니다.
해시가 맞는다는 사실도 모델이 정상이라는 보장은 아닙니다.

---

<a id="cpu-demo"></a>

## 부록 C. GPU 없이 출력 형식 살펴보기

GPU 없이 출력 형식이나 저장된 계산을 확인하려면 공개 예제를 재생하는 CPU 데모를 사용할 수 있습니다.
**모델 가중치를 받거나 GPU를 연결하지 않아도** 결과 형식과 근거 보고서를 확인할 수 있습니다.
Python **3.12를 권장**하며, 최초 패키지 설치에는 인터넷이 필요합니다.
기본 패키지의 소프트웨어 CI 범위는 Python 3.10–3.12입니다.

### 설치

아래 명령은 [고정된 텀프로젝트 제출 버전](#submission)의 CPU 데모를 설치합니다.
태그를 선택하면 이후의 `main` 변경과 관계없이 같은 제출본을 재현할 수 있습니다.

```sh
git clone https://github.com/chae0null/quantsentry.git
cd quantsentry
git checkout submission-2026-12-06-r5
python3.12 -m venv .venv
```

가상환경 활성화 — macOS/Linux:

```sh
. .venv/bin/activate
```

Windows PowerShell에서는 다음 명령을 사용합니다. Python 실행 파일 이름이 다른
환경에서는 위의 `python3.12`를 설치한 Python 3.12 실행 명령으로 바꾸세요.

```powershell
.venv\Scripts\Activate.ps1
```

이어서 저장소 루트에서 두 패키지를 설치하고 확인합니다.

```sh
python -m pip install . ./experimental
python -m pip check
quantsentry-experimental verify-install
```

### 데모 실행과 결과 열기

```sh
quantsentry-experimental demo --output outputs/demo
quantsentry-experimental audit-exp68 --repo .
```

첫 명령은 공개된 네 예제를 재생하고, 두 번째 명령은 공개 실험 기록의 점수와
판정 집계를 다시 계산합니다. 저장된 증거를 사용하는 데모이며,
새 모델을 검사하려면 [GPU 검사 안내](#gpu-inspection)를 따릅니다.

```text
outputs/demo/
├── README.md              # 네 예제의 판정과 보고서 링크
├── demo.json              # 데모 전체 검증 결과
└── <예제 ID>/
    ├── witness.md         # 의심 입력, FP/NF4 응답, 점수를 만든 근거
    ├── summary.md         # 판정 요약
    ├── overlap.md         # FP 응답과의 내용 겹침
    └── result.json        # 상세 수치와 재현 정보
```

먼저 `outputs/demo/README.md`를 열고, Smol BD 예제의 `witness.md`로 이동하세요.
그다음 Qwen 예제에서 판정을 보류한 이유를 확인하면 도구의 기본 사용 흐름을 볼 수 있습니다.
같은 출력 폴더는 덮어쓰지 않으므로 재실행할 때는 `outputs/demo-2`처럼 새 이름을 사용합니다.

### 실제 실행 기록

아래는 **실제 CLI 응답을 요약해 그린 실행 기록**입니다. 함께 공개한
[원문 출력](docs/validation/submission-20261206/demo-recording/commands.json)과
[텍스트 기록](docs/validation/submission-20261206/demo-recording/transcript.txt)으로 확인할 수 있습니다.

![실제 CPU CLI 실행 기록: 설치 확인, 네 예제 재생, 공개 산식 감사](docs/validation/submission-20261206/demo-recording/terminal.svg)

### 결과를 어떻게 읽나요?

| 판정 | 뜻 | 데모에서 볼 수 있는 사례 |
| --- | --- | --- |
| `suspicious` — 의심 | 적용한 기준을 넘는 증거가 있어 원문 검토가 필요함 | Smol BD. 반복 출력의 영향은 [검증 결과](#validation) 참고 |
| `no signal observed` — 신호 미관찰 | 주어진 검사 범위에서 의심 신호를 관찰하지 못함. 안전 인증과는 구분 | Smol `proj_new` |
| `insufficient inspection` — 검사 부족 | 정상 기준·호환성·측정 범위 등이 부족해 판정을 내리지 못함 | Qwen BD와 `proj_new`. 적격 정상 보정이 없어 보류 |

검사 명령의 종료코드는 각각 **1 / 0 / 2**입니다. `1`은 의심 판정이며 프로그램
고장을 뜻하지 않습니다. `2`에는 판정 보류와 실행 오류가 모두 포함되므로 JSON의
사유를 확인해야 합니다. `demo` 자체는 네 예제의 예상 판정과 원본 보고서 해시가
모두 일치하면 `0`으로 종료합니다.

네 예제는 세 판정 상태와 근거 보고서를 보여주는 사용 예제입니다.
