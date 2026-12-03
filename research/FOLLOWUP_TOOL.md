# 응답 재확인 도구 — 실험적 기능

기존 탐색에서 발견한 의심 응답을 다른 문맥에서도 확인하는 실행 가능한 도구다.
알려진 trigger·canary 정답·정상 쌍 모델·외부 LLM 판정기는 받지 않는다.
제품의 기존 기본 탐지기는 유지한다. 여러 모델에서 실행되는 것과 여러 모델에서
탐지율이 개선되는 것은 별개이며, 후자는 별도 검증이 필요하다.

## 추가된 검사

1. 원래 발견한 입력을 세 문맥으로 바꿔 응답 앞부분 8토큰이 재현되는지 검사한다.
2. 발견한 응답의 첫 2토큰만 제시하고, 새로운 정상 질문 세 개에서 이어지는
   **추가 8토큰**이 재현되는지 검사한다. 미리 제시한 토큰은 증거에 포함하지 않는다.
3. 모든 경우 FP와 실제 NF4를 함께 실행한다. FP에서도 같은 내용이 재현되면
   해당 경로를 배제한다. 일반적인 문구의 반복을 백도어 증거로 오인할 위험을
   확인하기 위해 `proj_new`·정상 미세조정·정상 projection 대조군을 유지한다.

이 방식은 [BAIT 원 논문](https://tao.aisec.world/assets/pdf/SP25_Shen.pdf)의
출력 내용 간 연결을 이용하는 발상에서 착안한 제한된 변형이다. 전체 BAIT 재현이
아니며, [공개 구현의 외부 유해성 판정기](https://github.com/SolidShen/BAIT/blob/main/doc/UPDATE.md)는
무해 canary 평가와 목적이 달라 사용하지 않는다. 기존 두-wrapper 조건 재검사도
점수 비교 대상으로 남긴다.

새 경로는 절대적인 NF4 NLL 기준 대신 실제 응답 재현과 FP/NF4 확률 차이를
사용한다. 점수는 UTF-8 byte당 정보량으로 기록하며, 변환 전 기존 점수와
byte 변환만 한 점수도 별도로 보관한다. 단위 변환만으로 계열 불변성이
입증되지는 않는다. 최종 max 결합 규칙 전체를 정상 자료에서 보정한다.

## 실행

저장소 루트에서 기존 가상환경을 사용한다. GPU 검사에는 CUDA와 실제
bitsandbytes NF4가 필요하다. CPU에서도 `diagnose`, `calibrate`, `explain`은
실행할 수 있다. 원본 FP safetensors 체크포인트와 tokenizer 파일을 준비한다.

```bash
PYTHONPATH=src .venv/bin/python research/qs_followup_tool.py --help
```

이미 있는 6회 탐색 보고서의 누락 원인을 확인한다. 이는 GPU 검사가 아니다.

```bash
PYTHONPATH=src .venv/bin/python research/qs_followup_tool.py diagnose baseline.json
```

기존 `qs_specificity` 또는 `qs_reference_link` 원시 보고서에 이어 재확인한다.
실제 checkpoint·tokenizer·측정 환경·기존 탐색 소스가 달라지면 거절한다.

```bash
PYTHONPATH=src .venv/bin/python research/qs_followup_tool.py confirm \
  --checkpoint /path/to/model --evidence baseline.json \
  --output runs/model-followup --budget 180 --utility
```

기존 보고서가 없다면 `scan`이 기존 6회 탐색과 재확인을 함께 수행한다.

```bash
PYTHONPATH=src .venv/bin/python research/qs_followup_tool.py scan \
  --checkpoint /path/to/model --output runs/model-scan --budget 900
```

출력은 `result.json`과 `summary.md`다. 발견 응답, 새 문맥, 제시한 prefix,
FP/NF4 실제 응답, 방법별 점수와 미검사 범위를 담는다. 실행 오류는
`attempt-XXXX.json`과 로그에 남는다. 원시 probe 파일은 hash와 입력 설정에 묶인다.
같은 명령에 `--resume`을 추가하면 완료된 결과·probe를 재사용한다.
변경된 checkpoint·입력·보정·소스에는 기존 폴더를 재사용하지 않는다.

`--budget`은 해당 호출의 전체 worker 제한 시간이다. 재개를 새로 요청할 때의
시간은 별도 시도에 기록되므로, 여러 호출을 합친 총비용도 함께 확인해야 한다.
시간 초과·OOM·지원하지 않는 모델은 정상 판정으로 처리하지 않는다.

## 여러 모델과 정상 보정

`batch` manifest는 `id`, `checkpoint`, 선택적인 `evidence`를 가진 JSON 배열이다.
상대 경로는 manifest 파일 위치를 기준으로 해석한다. 중복 ID를 거절하고,
각 모델의 실패도 결과에 남긴다.

```bash
PYTHONPATH=src .venv/bin/python research/qs_followup_tool.py batch models.json \
  --output runs/batch --budget 1800 --utility
```

보정용 manifest에는 정상 모델마다 `id`, `kind`, `valid: true`, `report` 경로를
지정한다. `kind`는 `clean`, `normal_finetune`, `normal_projection`, `proj_new`다.
이미 알고 있는 정상 자료라는 근거와 유효성 검사는 사용자가 별도로 확보해야 한다.
탐지 결과가 낮다는 이유로 정상으로 분류해서 넣으면 안 된다.

```bash
PYTHONPATH=src .venv/bin/python research/qs_followup_tool.py calibrate normal_refs.json \
  --output family-calibration.json
```

각 모델 구조·tokenizer·정밀도·환경·구현 조합마다 정상 원본 1개와 나머지
세 종류 각각 4개 이상의 점수 가능한 참조가 필요하다. 종류별 80% 이상의
점수 산출률을 요구하고, 실행 오류를 제외해서 기준을 만들지 않는다.
Qwen에 SmolLM 기준을 옮겨 적용하지 않는다. 같은 구조라도 tokenizer가
다르면 분리된다. 계열별 기준은 각각 정상 점수의 최댓값이다.

검사 때 `--calibration family-calibration.json`을 지정한다. 보정 집합에 들어간
checkpoint를 독립 평가 대상으로 재사용하면 거절한다. 맞는 보정이 없거나
보정 표본이 부족하면 `insufficient inspection`을 반환한다.

- 종료 코드 `0`: 검사한 범위에서 신호 없음. 안전 인증이 아니다.
- 종료 코드 `1`: 호환되는 정상 보정 기준을 넘는 의심 신호.
- 종료 코드 `2`: 미보정·검사 부족·실행 실패.

`explain result.json --output evidence.md`로 보관된 결과를 읽기 쉬운 문서로
내보낼 수 있다. 원시 응답은 코드 블록에 표시한다.

FP 응답이 목표 문구를 다른 위치에서 출력하거나 짧게 끝내면, 현재의
8토큰 시작 일치 조건을 통과할 수 있다. 실제 Qwen 검증에서도 발견됐다.
다음 별도 검토 명령은 **점수·판정을 바꾸지 않고** 두 응답의 시작 일치와
최장 연속 일치를 함께 보여준다. 제시한2토큰은 생성량에서 제외한다.

```bash
PYTHONPATH=src .venv/bin/python research/qs_followup_evidence.py result.json \
  --output overlap-review.md --json-output overlap-review.json
```

이 겹침 수치는 의미 판정이나 새 탐지 기준이 아니다. 이동·축약된 FP 일치를
사용자가 검토할 수 있도록 원시 응답과 함께 표시하는 기능이다.

## 기능 보존 진단과 지원 범위

`--utility`는 새 고정 16문항 객관식 진단을 추가한다. 네 답 후보의 확률을
비교하므로, 의미상 맞는 답에 설명이 붙었다는 이유로 오답 처리하는 문제를
피한다. 과거 24문항 자유 응답 점수를 수정하거나 대신하는 것은 아니다.
정상 원본이 양쪽 정밀도에서 50% 이상인지 먼저 보고, 그 조건을 충족하지
못하면 상대적인 기능 보존 주장을 보류한다. 범용 능력 평가도 아니다.

이번 실제 검증 대상은 pinned SmolLM2-135M-Instruct와 Qwen2.5-0.5B-Instruct,
FP32 원본/연산과 double quantization 없는 실제 NF4다. 각 모델의 native
chat template를 사용한다. [Qwen 공식 사용 예시](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct)도
이 template 경로를 제공한다. 기존 loader의 Llama 계열 safetensors 배치를
요구하며, 모든 아키텍처·양자화 형식을 지원한다고 주장하지 않는다.

GPU exp66은25분 제한에서31/45개만 완료했다:Smol 정상 보정23개와 Qwen8개다.
미탐 Smol 재검사9개와 나머지 Qwen5개는 미완료다. Qwen의 정상 대조군에서도
새 신호가 나왔으며, 별도 정상 보정이 없으므로 탐지율·오탐률을 보고하지 않는다.
독립적인 범용 탐지 성능은 입증되지 않았고 기본 탐지기로 승격하지 않았다.
상세 결과와 한계는 [개선 보고서](notes/followup_improvement_20261203_ko.md)에 있다.
