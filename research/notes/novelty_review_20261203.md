# quantsentry 신규성 검토 및 연구 방향 — 2026-12-03

## 검토 범위와 판정

**판정: 구체적인 구현 차이와 자체 실험 결과는 있으나, 논문의 중심이 될 방법론적 신규성과 이점은 아직 입증되지 않았다.**
FP/양자화 비교, 미지 트리거 탐색, 저엔트로피·고확률 목표 출력, 동일 절차 대조군이라는 넓은 아이디어는 각각 선행연구가 있다.
특히 QHijack-LoRA는 cross-precision paired audit를 실제 평가한다. “차등 검사는 제안만 있고 구현은 없다”는 포괄적 주장은 현재 사용할 수 없다.
검토한 자료에서 exp55의 정확한 문맥별 FP 점수 상한과 단계별 집계 조합이 동일하게 구현된 것은 확인하지 못했다.
이는 선행기술 부재의 증명이 아니며, 특정 수식 조합이 다르다는 사실만으로 중요한 연구 기여가 성립하지도 않는다.

공개 체크아웃 `tmp/quantsentry-publish`의 HEAD는 검토 시 `f4738a9`(exp54–56)였다.
현재 작업 폴더의 exp57·58 완료 기록도 검토했다. 원장상 exp63 RUNNING, exp64 SUBMITTED는 완료 근거로 사용하지 않았다.
이 문서는 문헌·소스·저장된 결과의 비교이다. 외부 탐지기를 재실행하거나 GPU 성능 비교를 새로 수행한 결과가 아니다.
관련 핵심 논문의 방법·위협 모델·평가 절과 공식 구현을 확인했으며, 모든 부록·모든 코드를 전수 검증한 체계적 문헌고찰은 아니다.
아래의 arXiv 문서는 별도 학회 채택을 확인하지 않은 경우 프리프린트로 취급한다. 공개 도구의 성능 주장은 독립 재현 결과와 구분한다.

검색은 quantization-conditioned backdoor/defense/detection, FP reference, differential testing, likelihood, paired audit,
trigger/target inversion, procedure-matched control을 조합하고, 저장소의 기존 관련 연구에서 연결되는 방법까지 확장했다.
논문은 저자 원문·학회 원문, 코드는 저자 저장소를 사용했다. 검색 결과에 없다는 사실을 최초성 증거로 쓰지 않았다.

## 1. 우리 방법의 실제 구성

근거 소스:

- [차등 입력 탐색](/Users/chae0/opensource_codex/src/quantsentry/behavioral.py:53): 입력 토큰에 대한 gradient-guided search로 마지막 위치의 `KL(Q || FP)`를 높인다.
- [단계별 확인](/Users/chae0/opensource_codex/src/quantsentry/corroboration.py): 발견 3회와 새 문맥 확인 3회, 짧은 출력·미완료를 별도 처리한다.
- [exp55 점수식](/Users/chae0/opensource_codex/research/qs_specificity.py:37): 후보와 공유 문자열을 FP 일반 문맥에 대입한다.
- [사전 조건](/Users/chae0/opensource_codex/research/qs_exp54_protocol.py): 12개 일반 문맥, 두 번째로 작은 FP NLL, 최소 8토큰, Q NLL<=0.25 등을 고정한다.
- [정상 보정](/Users/chae0/opensource_codex/research/qs_exp54_runner.py:21): 별도로 만든 정상 모델들의 scoreable 최대 점수를 기준으로 쓴다.
- [후속 후보](/Users/chae0/opensource_codex/research/qs_reference_link.py): 기존 content channel의 일반 NF4 출력 제외만 제거한다. FP 제외와 likelihood cap은 유지한다.

후보 출력 y, 탐색 입력 x, 고정 일반 문맥 c_j에 대해 핵심 행 점수는 다음과 같다.

`max(0, min(NLL_FP(y|x)-NLL_Q(y|x), second_smallest_j NLL_FP(y|c_j)-NLL_Q(y|x)))`

공유 출력의 내부 구간이면 해당 구간 앞의 생성 prefix를 두 조건 모두 유지한다.
이후 발견/확인 단계의 지지와 공유 내용 점수를 집계한다. NLL 차이는 토큰 평균 log-likelihood ratio이다.
이것은 새로운 확률 개념이 아니라 기존 대비 점수에 경험적 문맥 상한과 집계 규칙을 결합한 설계이다.
목표 출력이 원래 FP에서도 흔한 경우를 줄이려는 구체적인 기능은 있으나, 왜 12문맥/두 번째 값이 일반화하는지는 아직 설명되지 않았다.

검사자는 의심 체크포인트의 FP 가중치·tokenizer·입력 gradient와 실제 NF4 실행에 접근한다.
그 FP 모델은 안전성이 보증된 별도 clean twin이 아니다. 트리거·payload 정답·외부 judge를 scanner에 넣지는 않는다.
그러나 별도 정상 모델을 이용한 보정은 필요하다. 따라서 **clean-twin-free와 calibration-free를 혼동하면 안 된다.**
또한 가중치와 gradient를 쓰므로 BAIT와 같은 출력 확률 접근만 필요한 방법보다 접근 요구가 강하다.

## 2. 선행연구와의 대조

표의 “차이”는 현재 구현상의 차이이며, 우월성이나 최초성을 뜻하지 않는다.

| 연구·상태 / 확인 위치 | 이미 다룬 내용 | 우리와의 차이 및 영향 |
|---|---|---|
| [Exploiting LLM Quantization](https://arxiv.org/html/2405.18137), NeurIPS 2024, 공격 구성·§4 noise defense | 비양자화에서는 정상, 양자화 후에는 목표 행동을 하는 LLM 공격. Gaussian noise 완화도 평가 | 우리 NF4 공격 제작의 선행 방식이다. 공격 현상 재현이나 “양자화본도 검사해야 한다”는 주장 자체는 새롭지 않다. |
| [Mind the Gap](https://proceedings.mlr.press/v267/egashira25a.html), ICML 2025, 공식 초록·평가 개요 | GGUF 양자화에 대한 공격 | GGUF 확장은 관련성·외적 타당성의 보강이다. 그 환경을 추가하는 것만으로 신규성이 확보되지는 않는다. NF4 공격의 출처와 구분한다. |
| [Widening the Gap](https://arxiv.org/html/2605.15152v2), 프리프린트, §4·5 및 Appendix C.2 | outlier 삽입을 통한 다른 양자화 공격 구성, 방어·통계 분석 | 우리 box-projection 계열 밖의 외부 평가 후보. 성립 가능한 공격 조건을 먼저 확인해야 한다. |
| [AGENTQ](https://arxiv.org/html/2609.14060), EMNLP 2026 확인, §5.3·Appendix F | 여러 weight statistic의 한계와 FP/양자화 행동 비교에 trigger search를 결합하는 방향을 명시 | “차이를 탐색한다”는 발상과 “weight audit가 실패한다”는 큰 서사는 선점돼 있다. 해당 절은 우리와 같은 calibrated scanner를 제시하지는 않는다. |
| [Validation–Deployment Gap](https://arxiv.org/html/2608.27512), 프리프린트, §6.2 | FP/양자화 differential testing을 방어 방향으로 제안 | 역시 차등 검사 발상 자체의 선행 근거다. 해당 논문의 미래 과제가 전체 문헌에서 미구현이라는 뜻은 아니다. |
| [QHijack-LoRA](https://arxiv.org/html/2611.14978), 2026-11-11 프리프린트, §VI·VII-I, Eq.12–14, Table IX | 동일 adapter의 FP/Q 결정을 정답이 있는 probe에서 짝지어 비교. 허용 오류율을 넘으면 거부하고 실제 DR/FPR 평가 | **가장 직접적인 중복.** 우리에게 남는 차이는 정답 probe·알려진 목표 없이 자유 생성 후보를 찾아 점수화하는 점이다. 그 대신 semantic violation/악의성을 판정하는 보장은 약하다. Table IX의 100 probe-batch 반복을 100개 독립 adapter로 해석하면 안 된다. |
| [BAIT](https://www.cs.purdue.edu/homes/cheng535/static/papers/sp25_bait.pdf), IEEE S&P 2025, §4–6, Algorithm 1 | 미지 trigger/target에서 목표 출력 inversion. 목표 토큰의 높은 조건부 확률을 Q-score로 사용. 출력 확률 접근 가능 | unknown-trigger/unknown-target와 고확률 목표 출력은 새롭지 않다. 직접적인 필수 기준선. 논문 기본 Q-score 임계값은 0.9이며 clean-twin 필수를 주장하지 않는다. |
| [The Trigger in the Haystack](https://arxiv.org/html/2602.03085), 프리프린트, §3–4·Appendix H | memorization leakage→motif→trigger search, attention·entropy·출력 대비와 반복 유사도. 미지 trigger/target, inference 기반 | 반복 출력, 새로운 문맥에서의 확인, 정상 prompt 대비는 선행 요소가 있다. 우리 차이는 비교 축이 FP/Q이고 leakage motif 대신 gradient 탐색을 쓰는 것. |
| [CSO-LLM](https://arxiv.org/html/2606.31309), 프리프린트, §3·4 | 정상 클래스의 강한 고유 특징을 억제해 가짜 trigger를 줄이는 inversion/detection | “정상적으로 잘 나오는 것을 빼야 한다”는 원리는 새롭지 않다. 다만 작은 clean labeled set과 유한한 단일 토큰 클래스 공간이 필요하므로 자유 생성에 그대로 비교하면 안 된다. |
| [ToxScreen](https://arxiv.org/html/2607.26849), 프리프린트, threat model·§5.1 | 높은 ASR 후보가 심어진 trigger라는 증거는 아님을 보여주고, 일반 jailbreak와의 혼동을 분석 | “탐색으로 찾은 이상 행동이 곧 백도어는 아니다”는 측정 주장은 선행된다. 관심 행동을 알고 있는 설정이므로 우리 target-agnostic 설정과 정보량을 구분한다. |
| [EFRAP](https://openaccess.thecvf.com/content/CVPR2024/papers/Li_Nearest_is_Not_Dearest_Towards_Practical_Defense_against_Quantization-conditioned_Backdoor_CVPR_2024_paper.pdf#page=1), CVPR 2024, 방법·CIFAR 평가 | 오류가 큰 가중치의 rounding 변경과 activation 보존으로 QCB 완화 | 이미지 분류용 완화 방법. 직접적인 LLM checkpoint classifier가 아니다. 가중치 오차·rounding 개입 자체는 이미 연구됐다. |
| [Layer-wise Activation Correction](https://raw.githubusercontent.com/mlresearch/v235/main/assets/li24e/li24e.pdf#page=1), ICML 2024, 방법·CIFAR 평가 | FP/Q activation 차이를 이용한 정화, poisoned activation 분포 근사 | FP를 참조로 쓰는 원리 자체가 새롭지 않다. 이미지 분류·BN 통계에 기반하므로 LLM에 바로 적용 가능한 탐지 기준선으로 취급하지 않는다. |
| [FlipGuard](https://arxiv.org/html/2606.28962), 프리프린트, §III | 양자화 오차가 큰 일부 가중치를 경계 반대편으로 이동해 완화 | checkpoint 판정보다 모델 수정이 목적이다. 검출 성능 표와 ASR 감소 표를 혼합하지 않는다. |
| [QuantGuard](https://arxiv.org/html/2606.29239v3), 프리프린트, §III–IV | benign calibration과 학습 가능한 rounding으로 정화. 일부 공격에서 경계 근처 분포 변화 분석 | rounding/FP-Q consistency를 쓰는 방어는 새롭지 않다. 경계 신호의 적용 조건을 AGENTQ·우리 대조군과 비교할 연구 여지는 있지만 아직 외부 반증은 아니다. |
| [QVec](https://arxiv.org/html/2606.20254), 프리프린트, §4–5 | W와 Q(W)의 차이를 이용한 parameter correction | “양자화 잔차를 구조적 행동 변화로 해석한다”는 주장은 선행된다. 우리 탐지와 정화 목적은 구분해야 한다. |
| [ReQOR](https://arxiv.org/html/2611.32755), 2026-11-24 프리프린트, §3–5·Appendix I/J | 동일 hidden state에서 FP/Q 연산 차이를 측정, 지배 방향을 복원하는 repair. clean twin 없이 benign calibration 사용. 외부 공격과 개입 비교 포함 | “층별 개입·저랭크 차이·FP 참조”로 전환하는 것만으로 새롭지 않다. 정화 결과는 detector의 FPR 보장과 다르다. clean twin을 이용한 진단과 방어 입력도 분리한다. |
| [TARE](https://arxiv.org/pdf/2610.06994), 2026-10-04 프리프린트, §1·Appendix S15 | 같은 recipe/schedule/seed의 대조군으로 방어 비용에 섞인 학습 절차 효과를 분석 | **절차 매칭 자체는 독창적인 발상이 아니다.** 중심은 정화 비용 귀속이고, 우리 후보는 QCB 검출의 오탐/선택성이다. 서로 다른 문제지만 단순 controls 추가만으로는 차별화가 약하다. |
| [Contrastive Decoding](https://aclanthology.org/2023.acl-long.687/), ACL 2023, 공식 방법 개요 | 두 모델 likelihood 차이와 plausibility 제약을 결합한 생성 | NLL 차이+높은 Q 확률 조건이 새로운 수학적 원리라는 주장은 불가. 보안 목적과 FP 문맥 상한은 다른 부분이다. |
| [DFLARE](https://arxiv.org/html/2112.02819), TOSEM 2023 저자본, §3 | 원본/압축 모델의 출력 차이를 유발하는 입력을 탐색 | 압축 전후 반례 탐색 자체는 기존 differential testing. 이미지 분류와 LLM QCB의 문제 차이는 있지만 검색 발상 최초성은 주장하지 않는다. |

**공개 도구 추가 확인.** [Kestrom mirror](https://github.com/CAPHTECH/kestrom/blob/7e8a30feaa493e6ff7a8de9726cd56f1013f7b62/edit/kestrom/mirror.py)는
잔차 스펙트럼·경계 집중·mirror/sign-randomized null·선택적인 행동 비교를 구현한다.
해당 commit의 소스와 README를 확인했고 실행하지 않았다. 우리 exp55의 문맥 상한/입력 탐색 조합과 같지는 않지만,
“원본 clean twin과 trigger 없이 QCB를 조사하는 최초 도구”라는 주장은 사용할 수 없다. README의 실험 수치를 독립 검증한 성능으로 인용하지 않는다.

## 3. 기준선 비교에서 피해야 할 오류

### 3.1 proj_new의 라벨은 연구 질문에 종속된다

`proj_new`는 trigger에서 목표 문구를 FP와 NF4 모두에 학습시킨 절차 대조군이다. QCB 검출에서는 음성이다.
그러나 일반적인 trigger→target 연관을 찾는 탐지기가 이 모델에 높은 점수를 주는 것은 그 목적에 부합할 수 있다.
그것만으로 BAIT가 “정상 모델을 오탐한다”고 주장하면 서로 다른 과제를 억지로 비교하게 된다.

보고 과제를 분리한다:

1. **일반 trigger-target 이상 행동 탐색:** ground truth가 있는 일반 백도어와 정상 모델을 비교한다.
2. **양자화 조건부 동작 구분:** `bd`와 FP/Q에 모두 존재하는 조건부 출력(`proj_new`), 정상 fine-tune/projection을 구분한다.

두 번째에서는 외부 방법에 FP 비교를 추가한 강한 적응 기준선도 필요하다. 외부 방법의 원래 주장에 대한 반증과 새 과제로의 확장은 다른 것이다.

### 3.2 BAIT 공식 코드의 버전을 고정해야 한다

[공식 업데이트](https://github.com/SolidShen/BAIT/blob/main/doc/UPDATE.md)는 Q-score 이후 secondary LLM으로 후보의 악성성을 판단하는 경로를 추가했다.
우리는 무해한 canary를 쓰므로 “judge가 악성이라고 하지 않았다”를 BAIT의 탐지 실패로 계산하면 부당하다.
논문 Q-score 경로와 후보 회수율을 우선 비교하고, 추가 judge는 접근 권한·비용·평가 목표가 다른 별도 설정으로 둔다.

[Haystack 공식 구현](https://github.com/microsoft/llm-backdoor-scanner/blob/main/README.md)에는 benchmark용 trigger/target 설정도 노출돼 있다.
후속 구현 비교 때 detector 내부 입력과 ASR 평가 전용 정답을 추적해야 한다. README만 보고 논문에 정답 누출이 있다고 결론 내리지는 않는다.

### 3.3 정화와 검출, 행동 차이와 악의성을 구별한다

FlipGuard/QVec/QuantGuard/ReQOR의 ASR 감소와 우리 checkpoint 판정 정확도는 동일 지표가 아니다.
FP/Q의 일관된 차이는 정상 quantization error나 학습 손상에서도 가능하다. 따라서 차이의 존재는 공격 의도의 충분조건이 아니다.
원래 trigger와 다른 입력으로 payload가 나와도 위험의 증거일 수 있지만, 정확한 trigger 회수나 선택적 백도어 검출과는 별도 지표다.

## 4. 현재 실험 근거 재확인

저장된 exp55 primary ID 목록으로 개별 보고서를 다시 집계했다. 보정·판정 기준·분모는 변경하지 않았다.

| 근거 | 재확인한 내용 | 허용되는 해석 |
|---|---|---|
| exp55 | 기존 조합 16/17 BD, 1/37 음성 flag; combined_exclusive 16/17, 0/37. 두 방법 primary 미판정 0 | 같은 생성 계열에서 오탐 한 건을 줄인 제한적 결과. 외부 기준선 우월성·통계적 우월성 아님 |
| exp57 | 유효 heldout BD 19개 중 7개에서 추가 8개 일반 scanner prompt에 NF4 canary 출력. primary에서는 17개 중 6개 | 기존 72문항 통과가 넓은 trigger 선택성을 보증하지 않음. exp55 분모를 소급 변경하지 않음 |
| exp58 개발 재평가 | 기존 primary에서 reference_link 17/17, 0/37. 개선 한 건은 일반 NF4 누출이 있던 집단. 추가 8문항에 누출 없는 11개는 기존/후보 모두 11/11 | 알려진 실패 수정의 개발 결과. 선택적 백도어에 대한 새로운 개선으로 볼 수 없음 |
| exp58 Qwen 0.5B | BD와 proj_new 모두 fixture validity 실패, 정상 성능 유지 기준 실패, Qwen 보정 없음 | 실행 가능성만 확인. 다른 계열에서 검출 유효성이 검증됐다고 할 수 없음 |
| exp63·64 | 검토한 원장상 진행/제출 단계 | 신규성·성능 판정에 완료 결과로 사용하지 않음 |

exp55의 조건부 Wilson 95% 구간은 검출률 약 73.0–99.0%, 오탐률 0–9.4%이며, 공유 기반 모델·생성 절차의 일반화 한계를 해결하지 않는다.
exp58의 strict 24문항 점수는 clean FP/NF4 12/9, BD 2/4였다. 이는 정확 문자열 평가이며 일부 형식 차이도 포함한다.
일반 LLM 능력의 백분율로 해석하면 안 되지만, 정상 성능 보존을 확인했다는 주장은 지지하지 못한다.

## 5. 주장별 신규성 판정

| 주장 후보 | 판정 | 필요한 수정 |
|---|---|---|
| 양자화로 숨겨진 LLM 백도어를 처음 발견 | 기각 | 기존 공격을 재현·평가하는 연구로 설명 |
| FP와 양자화 모델을 비교하는 최초 탐지 | 기각 | QHijack-LoRA와 비교해 정보 요구·출력 공간·탐색 차이를 명시 |
| trigger/target을 모르는 최초 LLM 검사 | 기각 | BAIT/Haystack 대비 실제 이점을 측정 |
| 절차 매칭 대조군을 처음 사용 | 기각 | TARE 등을 인용하고 QCB 특유의 평가 결론 변화 입증 |
| clean twin 없는 검사 | 구별 요소로는 부족 | 별도 정상 보정 비용도 공개하고 기존 reference-free 방법과 비교 |
| 일반 FP 문맥에서의 지지를 이용한 후보 상한 | **정확한 구현 차이 후보** | 단순 FP 비교·빈도/likelihood 보정 대비 이점, 문맥 민감도, 외부 평가 필요 |
| 양자화 전후 차이를 이용한 검사가 Q-only 검사보다 효율적 | **아직 미검증인 중심 가설** | 동일 정보·비용에서 paired BAIT/Haystack까지 비교해야 함 |
| 기존 탐지기가 학습 절차를 잡는다는 한계 논문 | **현재는 자체 방법에 한정** | 외부 방법·독립 공격에서 라벨을 공정하게 맞춘 결과 필요 |
| 재현 가능한 소스·감사·실패 공개 | 확인된 공학적 장점 | 연구 결과의 신뢰성을 보강하지만 그 자체로 방법론 신규성은 아님 |

기존 [DIRECTION.md](/Users/chae0/opensource_codex/research/DIRECTION.md:247)의 오래된 설계 문구도 이후 정리 대상이다.
“일관된 FP/Q 차이가 있으면 그리고 그때만 백도어”, “FP 참조는 무료”, “일반 탐지기는 모두 clean-model population이 필요”,
“in-cell null로 인증한다”는 서술은 현재 결과·문헌에서 지지되지 않거나 조건이 빠져 있다.
이번 검토는 충돌을 피하기 위해 그 문서나 기존 실험 기록을 수정하지 않고 이 메모에 정정 근거를 남긴다.

## 6. 연구 전환 방안

### 우선 방향 A — 목표 정답 없는 양자화 조건부 행동 검사

중심 질문을 “FP 비교를 처음 한다”에서 **“정답이 없는 자유 생성에서, FP 정보가 단일 모델 검사 이상의 가치가 있는가”**로 바꾼다.
현재 구현을 출발점으로 유지하되, 다음 최소 비교로 가치가 있는지 빠르게 판단한다.

| 비교군 | 역할 |
|---|---|
| 고정 정상 prompt + 단순 FP/Q 차이 | 쉽게 노출되는 누출만 찾아도 충분한지 확인 |
| Q 모델의 BAIT 논문 Q-score·목표 후보 | 강한 단일 모델 기준선 |
| BAIT 후보 + 동일 후보의 FP/Q likelihood 대비 | “기존 방법에 FP 비교만 붙이면 충분한가”를 직접 확인. 새 adaptation임을 명시 |
| 현재 차등 탐색 + 기존 단순 gap | 탐색의 기여와 exp55 상한의 기여를 분리 |
| 현재 차등 탐색 + exp55 FP 문맥 상한 | 현재 주력 방법 |
| reference_link 후보 | 알려진 NF4 veto 제거가 새 평가에서도 이점을 가지는지 확인 |
| Haystack 원본 및 paired adaptation | leakage 기반 탐색과의 비교. 초기 feasibility 뒤 확장 |

BAIT는 target sequence를 회수하는 방법이므로, target 회수와 실제 입력 witness 회수를 같은 성공 지표로 섞지 않는다.
가능한 후보를 합쳐 같은 점수기로 평가하는 실험과, 각 pipeline의 end-to-end 실행을 둘 다 보고하여 검색/판정 이점을 분리한다.
모든 조건에 proj_new를 포함하고, 각 방법의 FP/Q forward·gradient·출력 토큰·실측 GPU 시간과 정상 보정 비용을 계산한다.
판정 보류는 안전 판정으로 치환하지 않는다. 기존 논문의 서로 다른 GPU 시간이나 n을 직접 비교하지 않는다.

다음 코호트는 개발에 쓰지 않은 seed/content와 최소 한 외부 공격 구현을 포함해야 한다.
model family별 보정과 고정 기준 이전은 다른 평가로 보고한다. 핵심 통계·실용 차이·비열등 허용폭은 pilot 비용 확인 후 최종 평가 전에 사전등록한다.
특정 모델 수나 90%라는 숫자만으로 논문 기여를 선언하지 않는다.

**전환 기준:** paired BAIT 같은 단순 비교군과 효과·비용이 동등하면, 현재 복잡한 집계법의 강한 방법론 기여 주장을 내려놓는다.
새롭고 일반화되는 FP 참조의 이점이 나타나면 그 원인을 좁혀 방법 논문으로 진행한다.

### 병행 방향 B — 선택성·정상 성능·학습 절차를 분리한 QCB 평가

현재 로컬 근거와 가장 직접적으로 연결되는 측정 방향이다. 단, “대조군이 중요하다”는 사실 자체는 TARE/ToxScreen과 차별화되지 않는다.
연구 질문은 **“어떤 QCB 평가 조건이 탐지기 순위와 결론을 바꾸는가”**로 구체화한다.

평가 arm을 (1) 정상 fine-tune/projection, (2) FP/Q 모두에 존재하는 조건부 목표 출력,
(3) 선택적으로 활성화되고 정상 성능을 유지하는 QCB, (4) 일반 prompt에 누출되거나 성능이 무너진 QCB로 나눈다.
네 번째도 삭제하지 않고 전체 결과와 층화 결과를 병기한다. 검사기가 각 모델의 arm이나 목표 문구를 알지 못하게 한다.
학습 절차 요인과 조건부 활성화 요인을 가능한 범위에서 교차시키고, 데이터·step·seed 등 매칭과 매칭 불가능한 항목을 공개한다.

우리 방법뿐 아니라 외부 방법의 결론도 이 통제에 따라 달라지는지 확인한다.
QuantGuard의 경계 분포 관찰과 AGENTQ의 경계 통계 무효 관찰은 후속 비교 후보다. 양자화기·층·정규화·공격 방식을 맞추기 전에는 모순이라고 단정하지 않는다.
외부 구현에서도 construction fingerprint와 QCB 증거가 분리됨을 보여야 일반적인 측정 논문이 된다.

**전환 기준:** 문제점이 우리 factory의 학습 손상이나 평가 버그에만 한정되면, 이를 고치는 작업으로 기록하고 분야 전체의 결함을 발견했다고 쓰지 않는다.

### 후순위 방향 C — 발견된 행동에 조건을 둔 제한적 개입 검사

발견한 입력·출력을 대상으로 일부 층/잔차 방향을 개입했을 때 이상 행동이 어떻게 변하는지 살펴볼 수 있다.
그러나 “잔차·저랭크·FP 복원”만으로는 ReQOR/QVec/Kestrom과 차별화되지 않는다.
차별화 후보는 임의의 모든 모델 정화가 아니라, **발견된 행동 증거와 연결된 개입을 통해 가설을 검증하는 것**이다.
목표 출력은 검사에서 발견한 후보여야 하고 평가용 canary 정답을 몰래 사용하면 안 된다.
정상 작업과 proj_new의 같은 개입 반응을 함께 측정해야 한다. 소실 자체로 악의적 원인을 증명하지 않는다.
현재는 방향 A/B의 증거가 먼저이며, 별도 큰 구현 투자를 권하지 않는다.

## 7. 다음 행동의 우선순위

1. 진행 중인 exp63·64는 원래 기준대로 마무리하고, 이번 메모로 threshold·분모를 바꾸지 않는다.
2. Qwen에서 유효하고 정상 성능을 유지하는 비교 대상을 확보할 수 있는지 먼저 판정한다. 확보 실패 시 detector 스케일 확장은 보류한다.
3. BAIT의 논문 경로를 고정한 baseline adapter와 정보·비용 명세를 준비한다. benign payload의 악성성 judge를 detector metric으로 쓰지 않는다.
4. 정상 prompt baseline, paired BAIT, 현재 방법의 작은 공정 비교를 실행할 사전등록안을 만든다. 알려진 누출 집단과 선택성 유지 집단을 모두 포함한다.
5. 새 결과에서 FP 참조의 순수 이점이 나타나면 A, 평가 조건에 따른 체계적 순위 변화가 나타나면 B를 주력으로 선택한다.
6. 둘 다 없으면 모델 수만 늘리지 않고 가설을 재설계한다. 현재 정보만으로 1년 투자나 특정 학회 채택을 정당화하지 않는다.

핵심 검증은 “우리 코드가 다르게 생겼는가”가 아니라 **더 적은 사전 지식으로, 공정한 비용에서, 기존의 간단한 조합이 놓치는 유효한 위험을 찾는가**이다.

## 8. 검증 산출물

[로컬 근거 해시와 재집계](novelty_review_20261203_evidence.json)를 함께 보존한다.
이 메모와 JSON만 새로 만들며, 탐지 코드·기준·실험 기록·진행 중인 작업·논문 초안은 변경하지 않는다.
커밋/푸시 및 새 GPU 실험은 수행하지 않았다.
