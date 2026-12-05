# 0.3 제출본 검증 — 2026-12-06

[사전 검증 조건](protocol.md)에 따라 외부 기법 확장, 중단 처리, 설치형 명령과
기존 증거 재현을 확인했다. 새 GPU 성능 실험은 이번 범위에서 제외했다.

| 검사 | 결과 | 원문 |
| --- | --- | --- |
| 전체 CPU 테스트 | 384개 통과, 생략0 | [JUnit](cpu-tests.xml) |
| 확장 및 프로세스 회귀 | 28개 통과. 정상 종료·시간 초과·SIGINT·SIGTERM 하위/손자 프로세스 정리 포함 | [JUnit](process-tests.xml) |
| 새 환경 기본 CLI | 47/47 | [JSON](installed-base.json) |
| 새 환경 연구자 명령 | 15/15 | [JSON](installed-research.json) |
| 독립 설치 예제와 고정 비교 | 12/12 | [JSON](installed-methods.json), [비교표](installed-methods.md) |
| 기존 공개 증거 재생·산식 감사 | 네 보고서 봉인 일치, 7,155/7,155 | [JSON](installed-smoke.json) |
| 실제 0.3 CLI 시연 | 설치 확인·데모·공개 감사 PASS | [출력](demo-recording/commands.json), [그림](demo-recording/terminal.svg) |

macOS ARM64/Python3.12의 새 가상환경에 세 wheel을 설치하고 저장소 밖에서
명령을 실행했다. torch는 설치하지 않았다. 설치된 Python 소스와 작업 소스,
wheel·검증 산출물 해시는 [verification.json](verification.json)에 기록한다.
기능 커밋 `5a97cc1`의 [Linux CI](https://github.com/chae0null/quantsentry/actions/runs/47550944082)는
6개 작업 모두 성공했다. [CI 원문](remote-ci.json)과 [새 공개 clone 확인](public-checkout.json)을 보존한다.
후속 검증 기록 커밋도 CI 성공 후 `submission-2026-12-06` 태그로 고정한다.
태그 주석에는 최종 커밋의 성공한 CI 주소를 기록하며 과거 태그는 이동하지 않는다.

첫 제한된 호스트 검사에서는 `ps` 실행 권한 때문에 프로세스 상태를 읽지 못했다.
동일 테스트를 호스트 프로세스 확인 권한으로 재실행해 통과했고, 검사를 약화하거나
생략하지 않았다. 초기 확장 비교의 clean 중복 거절도 [이전 기록](../method-extensions/README.md)에 보존한다.

외부 기법 실행은 Linux/macOS의 상속된 프로세스 그룹을 정리한다. 신뢰하는 코드의
자원 정리 기능이며 보안 샌드박스가 아니다. 별도 세션으로 이탈하는 악의적 코드까지
격리하지 않으며, Windows에서는 외부 기법 실행을 시작 전에 거절한다.

기존 core·연구 소스·동결 엔진·탐지 임계값과 실험 결과는 변경하지 않았다.
과거 원고는 현재 공개 트리에서 제외하고 로컬 원본과 과거 Git 이력을 보존했다.
Smol 반복 출력 혼동과 Qwen 보정 부재는 해결됐다고 주장하지 않는다.
**소프트웨어 검사 통과는 독립 탐지 정확도 입증이나 안전 인증이 아니다.**

재현은 README의 테스트 명령과 CI의 세 wheel 빌드·설치형 검사 절차를 따른다.
e-Class 제출은 수행하지 않았다.
