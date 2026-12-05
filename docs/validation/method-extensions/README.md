# 외부 기법 확장 초기 검증 — companion 0.3.0a1

이 폴더는 프로세스 종료 보완 **이전**의 초기 확장 검증 기록이다. 당시 소스 해시와
실패/성공 결과를 그대로 보존한다. 최신384개 검사와 설치본 검증은
[현재 제출 기록](../submission-20261206/README.md)을 따른다.

2026-12-06 KST. [사전에 정한 소프트웨어 검증 조건](protocol.md)에 따라 확인했다.
범위는 외부 CPU 분석 기법의 등록·실행·보정·비교이며, 새 GPU 탐지 성능 실험이 아니다.
[최종 검증 요약과 소스 해시](verification.json)에서 설치된 코드와 작업 소스의 일치를 확인할 수 있다.

| 검증 | 결과 | 근거 |
| --- | --- | --- |
| 전체 CPU 테스트 | 378개 통과, 생략 0개. 신규 확장 테스트 22개 포함 | [JUnit 기록](cpu-tests-final.xml) |
| 새 환경의 외부 패키지 명령 | 12/12 통과, torch 미설치, 저장소 밖 실행 | [설치형 최종 결과](installed-methods-final.json) |
| 기존 설치형 검사 | 47/47 통과 | [기존 CLI 검사](installed-base-acceptance-final.json) |
| 기존 연구자 명령 | 15/15 통과 | [연구자 명령 검사](installed-research-acceptance-final.json) |
| 공개 GPU 증거 재생·산식 감사 | 네 예제의 보고서 해시 일치, 7,155/7,155 통과 | [설치·재생 검사](installed-smoke-final.json) |

## 첫 실패와 보완

[R0](installed-methods-r0.json)는 공개 평가 명단을 고정하는 단계에서 실패했다.
`e55__cal-clean`과 `e65__smol65-clean`의 체크포인트가 같아 중복 방지 기능이
비교를 거절한 것이다. 첫 실행의 임시 출력 전체는 남지 않았으며, 관찰한 오류와
중복 체크포인트 해시를 요약 기록했다.

기본 중복 거절을 유지하면서 명시적인 `retain_as_abstention` 정책을 추가했다.
이 정책은 겹친 사례의 점수를 계산하지 않고 원래 유효 표본 분모에 보류로 남긴다.
해당 모델에 점수 함수를 호출하지 않는 회귀 검사도 포함했다. R1은 통과했으며 최종본은
초대형 정수 입력도 예외 종료 대신 잘못된 수치로 거절하는 경계 검사를 추가했다.
임계값, 점수 계산법,
예제 n-gram 설정이나 기존 유효성 라벨을 바꾸지 않았다.

## 공개 자료로 실행한 비교의 의미

기존 정상 보정 23개, 평가 22개 기록을 사용했다. 평가 명단에는 Smol 9개와 Qwen
13개, 무효 모델, BD/`proj_new` 짝과 clean을 모두 유지했다. 결과는
[비교 표](installed-methods-final.md)와 [원시 결과](installed-methods-final.json)에 있다.

기존 anchor 어댑터와 반복성 예제의 Smol 판정은 이 자료에서 같았다. Qwen은 적격
정상 기준이 없으므로 판정을 보류했다. 겹친 Smol clean도 보류했다. 이것은 예제가
더 우수하다는 증거가 아니며, 반복성도 같은 개발 사례에 반응한다는 관찰이다.
`prospective_improvement_gate=INCONCLUSIVE`, `independent_efficacy=NOT_ESTABLISHED`를 유지한다.

## 재현

```sh
# 일반 개발 환경
python -m pip install '.[test-cpu]' ./experimental
python -m pytest -q -rs
python tools/check_doc_links.py

# 별도 CPU 가상환경: 빌드한 core/companion/example wheel 세 개를 설치한다.
# 이 환경에는 torch를 설치하지 않는다.
python -m pip install /path/to/wheels/*.whl
python -m pip check
python tools/acceptance_methods.py --repo . --output outputs/method-acceptance.json
```

새 환경 검증은 Python 3.12, macOS ARM64에서 수행했다. Linux의 GitHub Actions에도
같은 설치형 검사를 추가했으나, 이 초기 기록 당시 원격 CI는 실행하지 않았다. 이후 공개 검증은 위 최신 기록에 연결한다.
기존 고정 연구 소스·원시 결과·제출 태그는 수정하지 않았다.
