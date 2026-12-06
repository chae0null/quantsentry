# r4 제출 전 최종 점검

최종 제출 태그는 **`submission-2026-12-06-r4`**이다.
첫 화면을 개편한 README, GIF·MP4, 두 모델 입력 경로의 확인 결과를 포함한다.
[Release](https://github.com/chae0null/quantsentry/releases/tag/submission-2026-12-06-r4)에
정확한 커밋과 해당 커밋의 성공한 CI를 연결한 뒤 태그를 고정한다.

## 평가 기준 대조

| 항목 | 확인한 상태 |
| --- | --- |
| 공개 repository | GitHub API에서 public 상태 확인 |
| README | 프로젝트 목적·입력/결과·직접 구현·두 실행 경로·검증·출처·한계 포함 |
| 동작·시연 | 설치형 CLI 인수 검사, 아래 실제 입력 경로 확인, 원본과 연결한 GIF·MP4 |
| 라이선스·출처 | 루트 MIT 및 패키지 메타데이터, 라이브러리·모델·선행 방법과 직접 구현 구분 |
| 개인 제출 | 작성자 chae0null. 팀원별 Git 기여 조건은 해당 없음 |
| 제출본 식별 | README·설치 명령·제출 보고서의 현재 버전을 r4로 통일 |
| 실제 e-Class 제출 | 아직 수행하지 않음. [제출 URL과 문안](../../GRADING_EVIDENCE.md#e-class에-제출할-내용) 제공 |

확인 범위에서 명시적인 형식 요건의 누락은 발견하지 않았다. 아이디어·난이도·완성도의
상대평가 점수는 보장하지 않는다. Qwen 판정 보류와 독립 탐지 성능 검증 부족은
완성도 평가에 영향을 줄 수 있는 연구 과제다.

## 실행 확인 결과

| 확인 | 결과와 범위 |
| --- | --- |
| 전체 CPU 테스트 재실행 | **406 통과, 실패·오류·생략 0** — [JUnit](cpu-tests.xml) |
| 예제 모델 준비 | 빈 캐시에서 고정 Smol revision 다운로드 및 준비 성공, 약 8.96초. 기존 캐시의 체크포인트 식별자와 일치 |
| 사용자 모델 입력 경로 | 별도 폴더의 공개 Qwen FP 파일을 직접 전달. 공백이 있는 경로와 원본 식별자 처리 확인. 사용자 임의의 새 모델을 검증한 것은 아님 |
| 실제 `scan` 명령 | 두 경로 모두 입력 확인 후 CUDA 부재를 기록하고 종료코드2로 중단. 새 GPU 측정·최종 보고서 생성은 완료하지 못함 |
| GPU 가용성 | 로컬은 CUDA 없음. Colab T4 재연결도 사용량 제한으로 거절됨 |
| 실패·재개 처리 | 덮어쓰기 거절, 원래 실패 파일 보존, 재시도 추가, 변경된 체크포인트의 재개 거절 확인 |
| 근거 보고서 | 기존 EXP71의 BD·`proj_new`·clean 각각에서 설치된 `witness` 명령으로 Markdown·JSON 생성 성공 |
| 기존 GPU 기록 재검증 | **48/48 통과**. 새로운 모델 측정이나 독립 정확도 실험이 아님 |
| 관련 경로 테스트 | 입력·검사·재개·보고서 테스트 **34개 통과, 생략0**. 위 전체406개에 포함되는 부분집합 |
| 미디어 | GIF·MP4 해시 재확인. 이전 제작 검증에서 GIF 10프레임·35초 및 MP4 전체 디코딩 통과 |

두 입력 경로는 제출본과 동일한 core0.6.0·companion0.3.0a1 엔진을 설치해 실행했다.
이 로컬 점검은 CPU 의존성을 재사용했으며, 깨끗한 CUDA 환경의 새 완주 검증은 아니다.
별도의 GitHub CI가 새 환경 설치·인수 검사·공개 산식 감사를 수행한다.

## 실행 상태 해석

현재 `gpu_started`는 측정 subprocess를 시작했음을 나타낸다. 실제 CUDA 작업이
시작됐거나 완료됐다는 증거로 사용할 수 없다. 이번 GPU 없는 실행에서도 true가
기록됐지만, 판정은 `insufficient inspection`이고 오류·실패 파일이 보존됐다.

완료 여부는 `measurement/result.json`, `review/result.json`과 실행 기록으로 확인한다.
실패 원인은 `measurement/worker-*.log`에도 기록된다. r4에서는 이 해석을 README에
명시했으며, 동결된 엔진의 동작·판정 기준은 바꾸지 않았다.

## 원문과 재현

- [종합 검증 기록·해시](verification.json)
- [명령·stdout·stderr](two-path-commands.json)
- [두 입력 경로의 결과·worker 오류](two-path-results.json)
- [빈 캐시 다운로드](online-download.json)
- [덮어쓰기·재개 확인](resume-checks.json)
- [EXP71 감사 48개](exp71-audit-summary.json)
- [기존 EXP71 원본](../../../research/kaggle_runs/exp71_isolated_correction_20261205/completed-v1/)

개인 기기의 checkout·home·임시 환경 경로는 표식으로 바꿨고 JUnit의 hostname을 제거했다.
모델 가중치·인증 정보는 포함하지 않는다. 이전 검증과 원본 실험 기록은 보존했다.

전체 테스트는 저장소 루트에서 `python -m pytest -q -rs`로 실행한다.
새 모델 준비와 GPU 검사 명령은 [README](../../../README.md#quickstart)를 따른다.
GPU 기록 감사는 다음 명령으로 재계산한다. 출력 파일은 새 경로를 사용한다.

```sh
python research/audit_exp71.py \
  --folder research/kaggle_runs/exp71_isolated_correction_20261205/completed-v1/extracted/run \
  --output outputs/exp71-submission-audit.json
```
