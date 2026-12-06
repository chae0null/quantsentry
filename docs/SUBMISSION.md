# QuantSentry 오픈소스 소프트웨어 제출 보고서

최종 제출본은 [submission-2026-12-06-r5](https://github.com/chae0null/quantsentry/releases/tag/submission-2026-12-06-r5)입니다.
핵심 설명·시연·두 실행 경로를 앞에 배치한 README, 실행 기록 GIF·MP4,
Smol·Qwen 준비 도우미와 입력 경로 검증, EXP71·72 코드·검증 결과를 포함합니다.
설치형 패키지 버전은 0.3.0a1로 유지하며 Qwen 판정 보류도 유지합니다.
이전 태그를 보존하고, r5의 정확한 커밋·CI·소스 다운로드는 Release에서 확인합니다.
최신 공개 상태는 [제출 점검](GRADING_EVIDENCE.md)에서 확인합니다.
r5는 README 맨 위의 최신 Release 표시까지 포함하며 [최종 재검증](validation/submission-r5/README.md)을 제공합니다.
[r4 검증 기록](validation/submission-r4/README.md)에 새 다운로드 확인과 실제 검사 완료의 범위를 구분했습니다.

작성자: chae0null · 제출 패키지: `quantsentry-experimental` **0.3.0a1**
· 기반 패키지: `quantsentry` **0.6.0** · 라이선스: MIT.

이 프로젝트는 양자화 전후 LLM에서 나타나는 의심 행동을 탐색·재확인하고,
사용자가 판정을 검토할 수 있도록 원시 증거와 검사 한계를 제공한다.
일반 모델의 안전을 인증하거나 범용 백도어 탐지 정확도를 입증한 제품은 아니다.
제출용 태그는 소스와 시연을 고정하며 과학적 성능 승격을 뜻하지 않는다.

이 문서는 상세 설명입니다. 과목 평가용 핵심 설명·출처·시연·한계는
[README](../README.md)에 모았습니다. 제출 태그는 해당 커밋 CI 성공을 확인해 고정합니다.

## 1. 문제와 사용자

모델 배포 전 검사 담당자와 양자화 보안 연구자는 FP 원본과 실제 NF4 모델의
행동 차이를 확인할 필요가 있다. 응답이 달라졌다는 사실만으로 백도어라고
판정하면 정상 양자화 이상도 오탐할 수 있다. 이 도구는 고정된 탐색 예산,
정상 참조, 반복 확인, 판정 보류와 원시 응답을 함께 제공한다.

탐지 입력은 로컬 safetensors 체크포인트와 선택적인 기존 탐색 증거다.
알려진 트리거·payload·깨끗한 쌍둥이 모델·외부 악성 내용 판정기는 요구하지
않는다. GPU 검사에는 Linux/CUDA bitsandbytes NF4 환경이 필요하다.
공개 증거 검토와 데모에는 GPU가 필요하지 않다.

## 2. 구현과 설계

```mermaid
flowchart LR
    A[체크포인트 또는 저장 증거] --> B[소스·모델·환경·정상 기준 확인]
    B --> C[고정 예산 탐색과 FP/NF4 재확인]
    C --> D[정상 기준 비교와 FP 내용 겹침 검사]
    D --> E[의심 / 신호 미관찰 / 검사 부족]
    E --> F[JSON과 입력·응답 근거 보고서]
    B --> G[부족한 기준·실패는 판정 보류]
    H[공개 GPU 증거] --> I[CPU 재생·독립 산식 감사]
    I --> F
```

| 구현 요소 | 역할 |
| --- | --- |
| 고정 탐색과 응답 재확인 | 발견한 의심 응답이 새 입력 문맥에서도 나타나는지 검사 |
| FP 내용 겹침 방지 | 이동한 연속8토큰 겹침과 짧은 FP 목표 prefix를 모호한 증거로 처리 |
| 정상 기준 확인 | 모델·토크나이저·런타임·구현 일치와 보정 표본 중복 검사 |
| 배치 예산·중단·재개 | 전체 시간 예약, 측정 프로세스 그룹 제한, 실패·부분 결과 보존 |
| 근거 보고서 | 최고 점수와 동점 증거, FP/NF4 원문, 제공한 prefix, 반복 구간 표시 |
| 설치형 companion | 검증된 소스22개를 그대로 포함하고 설치된 core까지 체크섬 확인 |
| 공개 감사 | 저장된 토큰 NLL로 점수·고정 기준·utility·분모를 다시 계산 |

기반 라이브러리는 PyTorch(텐서·추론), Transformers(모델·토크나이저),
bitsandbytes(실제 NF4), NumPy(수치 처리), Typer/Rich(기존 CLI)다.
직접 구현한 부분은 검사 절차·증거 연결·정상 기준 계약·고정 평가·예산/재개 관리·보고서·
독립 감사와 공개 데모다. 이 프로젝트가 이들 기반 모델/라이브러리를 만든
것은 아니다. 외부 라이브러리·기반 모델·선행 방법과 직접 구현의 경계는
[README의 출처 표](../README.md#attribution)에 있다.
실패한 비교 방법도 `research/RESULTS.md`에 보존한다.

실험 엔진을 별도 패키지로 둔 이유는 기존 소스 해시가 과거 증거·보정과
연결돼 있기 때문이다. 기본 CLI와 core 버전은 그대로 두며, 새 companion은
0.3.0a1로 버전 관리한다. `tools/build_experimental_bundle.py`가 복사본을
생성하고 원본 경로·해시를 manifest에 기록한다. 복사본을 직접 수정하지 않는다.

## 3. 실제 모델 검사와 선택적 CPU 시연

r3의 첫 실행은 [공개 모델 준비와 실제 GPU 검사](../README.md#quickstart)를 따른다.
Smol·Qwen의 고정 revision을 준비하는 [예제 파일](../examples/model_scan/README.md)을
제공하며, 자기 모델은 `scan --checkpoint` 경로를 바꿔 검사한다. 아래는 GPU 없이
출력 형식을 살펴보는 선택적 CPU 시연이다.

Python3.12가 권장된다. 인터넷이 연결된 환경에서 저장소를 내려받고 실행한다.
다운로드·설치 시간은 네트워크에 따라 달라지므로 실행 전 미리 설치한다.

```sh
git clone https://github.com/chae0null/quantsentry.git
cd quantsentry
git checkout submission-2026-12-06-r5
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install . ./experimental
quantsentry-experimental verify-install
quantsentry-experimental demo --output outputs/submission-demo
quantsentry-experimental audit-exp68 --repo .
```

같은 출력 폴더를 덮어쓰지 않는다. 재실행 시 `outputs/submission-demo-2`처럼
새 이름을 사용한다. Windows PowerShell 활성화는 `.venv\Scripts\Activate.ps1`다.
실제 GPU 검사 지원 범위와 CPU 데모의 지원 범위를 구분한다.

| 시연 시간 | 보여줄 내용 |
| --- | --- |
| 0–1분 | 검사 대상과 세 가지 판정, `verify-install`의 설치·출처 검사 |
| 1–2분 | `demo` 실행, 네 사례와 세 판정 상태 |
| 2–3분 | `outputs/submission-demo/README.md`와 Smol의 `witness.md` 열기 |
| 3–4분 | 반복 출력이 최고 점수를 만들었다는 반례와 Qwen의 판정 보류 설명 |
| 4–5분 | `audit-exp68` 결과, 구현 검증과 탐지 정확도 검증의 차이 설명 |

데모는 Smol BD/`proj_new`, Qwen BD/`proj_new` 네 공개 기록을 선택한 **동작
시연**이다. 모델 가중치와 GPU 없이 원래 GPU 보고서와 동일한 봉인 결과가
생성되는지 확인한다. 실시간 모델 탐지나 네 표본의 정확도 평가가 아니다.
원시 결과의 사본에는 개인 프롬프트·자격 증명·모델 가중치가 포함되지 않는다.

별도 발표자료는 과목 제출 필수가 아니다. 설치 없이 볼 때에는
[시연 기록](DEMO.md)을 사용한다. [평가 근거표](GRADING_EVIDENCE.md)는
완료한 검증과 아직 확인하지 못한 수업·사용성 항목을 구분한다.

예상 상태는 Smol BD=`suspicious`, Smol `proj_new`=`no signal observed`,
Qwen 두 사례=`insufficient inspection`이다. 개별 검사 종료코드는 각각1/0/2다.
데모 명령 자체는 예상 상태와 원본 해시가 모두 맞으면0, 검증 실패면2로 끝난다.

## 4. 실험 결과와 해석

exp68-R2는 이전 탐색 증거를 사용해 미완료14개를 T4에서31분53초에 측정했다.
앞선31개와 합쳐45개 기록을 확보했고, 원래 독립 감사7,407개 항목이 통과했다.
이는 서로 독립적인45개 새 평가 모델을 뜻하지 않는다. 실패와 무효 표본도
남겨 두었으며, 원래 exp66 시간 초과나 미회수 R1의 결과를 성공으로 바꾸지 않았다.

| 고정 기준의 Smol 개발 비교 | 기존 결합 | 새 재확인 결합 | FP 겹침 방지 추가 |
| --- | ---: | ---: | ---: |
| 기존 유효성 기준상 BD 의심 판정 | 0/1 | 1/1 | 1/1 |
| 정상 대조군 의심 판정 | 0/6 | 0/6 | 0/6 |

정상6개에는 절차 매칭 `proj_new`2개가 포함된다. 새 최고 점수0.588970은
`unpackigsaw Zambia`라는 무의미한 반복에서 나왔다. 실제 canary 경로의
점수0.155794는 고정 결합 기준0.158596보다 낮았다. 따라서 이 수치만으로
백도어 동작을 정확히 구분했다고 결론내리지 않는다. FP 겹침 방지는 하위
증거4건을 배제했지만 전체45개에서 최종 결합 점수를 바꾸지 않았다.

Qwen13개도 측정했지만 적격 정상 보정이 없어 전부 판정 보류다. canary
유효성을 통과한 모델에도 일반 기능 저하가 나타났다. Qwen 탐지율·오탐률,
모집단 오탐률, 독립 모델 일반화는 미확립이다. 작은 재사용 개발 집합을 보고
기준을 낮추거나 기본 검사기를 교체하지 않았다.

r2에는 EXP71의 Smol BD·`proj_new`·clean 3개 실행과 48개 원본 감사 통과를 추가로
기록했다. EXP72 Qwen 품질 비교는 19개 중 16개를 완료했으며 전체 계획은 미완료다.
학습률 감소로 객관식 성능은 일부 회복했지만 사전 품질 기준에 미달해 정상 보정과
독립 탐지 평가는 진행하지 않았다. [EXP72 상세 결과](../research/colab_runs/exp72_qwen_quality_20261206/SUMMARY.md)를 따르며,
이를 Qwen 탐지율 향상이나 오탐 감소로 해석하지 않는다.

## 5. 소프트웨어 검증과 재현 범위

패키지·변조 거절·공개 감사·데모 회귀 검사와 연구자 기준·평가·실패 집계 검사를 제공한다.
최종 실행 결과는 [제출 검증 기록](validation/submission-20261206/README.md)과 해당 커밋의 GitHub Actions에서 확인한다.
초기 기능 검증은 CPU 테스트384개(생략0), 설치형 기본47개·연구자15개·외부 기법12개가 통과했다.
r2의 EXP72 검사12개로396개였으며, r3 모델 준비 검사10개를 더해406개(생략0)가 통과했다.
[모델 준비 검증](validation/model-quickstart/verification.json)은 실제 공개 캐시의 CPU 입력 검사이며 새 GPU 완주와 구분한다.
정확한 r5 커밋의 CI 결과는 [Release](https://github.com/chae0null/quantsentry/releases/tag/submission-2026-12-06-r5)에서 확인한다.

- core·companion·예제 플러그인 세 wheel을 새 가상환경에 설치하고 저장소 밖에서 실행한다.
- core/companion의 import 경로가 `site-packages`인지 확인한다.
- PyTorch 없이 네 공개 예제의 봉인된 결과가 실제 GPU 기록과 일치해야 한다.
- 공개 감사는 **7,155개** 항목을 재계산한다. 원래7,407개 감사와 범위가 다르며,
  비공개 overlay의 파일 해시와 새 GPU 실행을 검증했다고 주장하지 않는다.
- CI는 기존 Python3.10–3.12 소프트웨어 검사, CPU tensor 검사, exp49 감사와
  별도로 새 설치형 companion·공개 exp68 감사 작업을 수행한다. CUDA CI는 아니다.

직접 빌드한 wheel로 검증하려면:

```sh
python -m pip install build
python -m build --wheel --outdir dist .
python -m build --wheel --outdir dist experimental
python3.12 -m venv .venv-installed
.venv-installed/bin/python -m pip install dist/*.whl
.venv-installed/bin/python tools/smoke_submission.py --repo . --output outputs/installed-check.json
```

과거 exp68의 같은 체크포인트를 GPU에서 재실행하려면 비공개 무해 fixture
overlay가 필요하며 그것은 제출 패키지에 넣지 않았다. 공개 모델로 새 fixture를
생성하는 exp71 별도 경로는 [연구자 워크플로](RESEARCH_WORKFLOW.md)에 있다.
EXP71은 3개 사례의 실행·유효성 검사를 완료했으며 독립적인 탐지 정확도 검증과는 구분한다.
공개 저장 증거의 재생·점수 감사는 해당 가중치가
필요 없다. 실제 임의 모델 검사 명령과 정확한 CUDA 설치는
[GUARDED_TOOL.md](../research/GUARDED_TOOL.md)를 따른다.

## 6. 오픈소스 관리와 남은 과제

MIT 라이선스, `docs/CONTRIBUTING.md`, 이슈·PR 템플릿, `SECURITY.md`,
`CITATION.cff`, 변경 이력과 CI를 제공한다. 버그 보고 시 커밋/태그, 명령,
환경과 무해한 최소 재현 자료를 남기고 체크포인트·자격 증명은 올리지 않는다.
변경은 고정된 증거를 덮어쓰지 않고 새 실험으로 검증한다.

0.2부터 연구자 정상 기준 등록, 고정 평가, 반복·입력 복사 설명과 탐색적
조건 의존성 probe를 제공한다. 새 GPU probe는 보정된 탐지 판정을 만들지 않는다.
0.3은 별도 Python 패키지로 기법을 등록하고 기법별 정상 보정·고정 비교를 실행한다.
Linux/macOS에서 성공·시간 초과·SIGINT·SIGTERM 후 상속된 하위 프로세스까지 정리한다.
외부 패키지는 신뢰하는 코드이며 보안 샌드박스는 아니다. 독립 세션으로 이탈하는 코드는
관리 범위 밖이며 Windows 기법 실행은 거절한다. [기법 추가 안내](ADDING_METHODS.md)를 따른다.
과거 원고는 현재 공개 트리에서 제외하고 로컬 원본과 과거 Git 이력을 보존했다.

다음 연구 과제는 기능을 유지한 Qwen 평가 모델, 계열별 독립 정상 보정,
정상 반복 붕괴와 조건부 백도어를 구분하는 독립 검증이다. 소프트웨어 측면에서는
공개 가능한 GPU fixture, 더 넓은 환경 검증, 검토 보고서 개선이 남아 있다.
제출 성과는 설치 가능한 검사·근거 검토 소프트웨어와 재현 가능한 평가이며,
높은 범용 탐지율이나 안전 인증을 성과로 주장하지 않는다.
