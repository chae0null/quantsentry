# 텀프로젝트 평가 기준과 제출 점검

2026-12-06 사용자가 다시 제공한 실제 과목 공지와 대조했다. 공지 원본 이미지는
저장소에 재배포하지 않는다. 개인 제출이며 작성자/관리자는 chae0null이다.
평가는 아이디어·창의성, 완성도, 난이도를 고려한 상대평가(총30점)다.
감점 항목 통과가 만점 보장은 아니다.

## 공지의 제출 요건

- 마감: **2026-12-06 23:59**, 과목 공지의 한국 시간 기준.
- 제출: e-Class > 과제 > Term Project Submission에 repository URL.
- 소스 ZIP 표기는 제공된 공지에서 취소선 처리돼 있어 필수로 간주하지 않는다.
- 프로젝트 설명은 README.md에 작성한다. 별도 발표자료는 필요하지 않다.
- 개인/팀 수행 가능. 이번 제출은 개인이므로 팀원별 commit 조건을 적용하지 않는다.

## 감점 항목별 확인 가능한 근거

| 공지 항목 | 현재 증거 | 범위와 남은 제한 |
| --- | --- | --- |
| 출처 없이 외부 코드를 사용하면 F | [README 출처 표](../README.md#attribution) | 라이브러리·모델·선행 방법·직접 구현을 구분. 모든 코드의 독립 법률 감사를 뜻하지 않음 |
| 공개 저장소 없음: 최대−10 | [공개 저장소](https://github.com/chae0null/quantsentry) | 제출 대상 변경도 실제 push·CI 결과로 확인해야 함 |
| 결과물 미동작: 최대−10 | 새 환경 wheel 설치, CLI 인수 검사, [실제 명령 출력](validation/submission-20261206/demo-recording/commands.json) | CPU 실행·저장 증거 재생과 새 GPU 측정을 구분 |
| 미완성: 최대−5 | 0.3.0a1 기능·지원 범위와 소스, EXP71 실행 기록 | 조건 의존성 기능은 탐색적. EXP71의 3개 사례는 완료했지만 EXP72 전체 계획과 Qwen 탐지 검증은 미완료 |
| README 부재/공백: −5 | [README](../README.md) | 프로젝트 소개·구현·설치·시연·결과·출처·한계를 한곳에 제공 |
| README 설명/데모 부족: 최대−4 | README 내 [실행 GIF·MP4와 원문](media/model-demo/README.md), 예제 결과·사용 명령 | 새 모델 준비 출력과 기존 GPU 기록을 구분한 요약 렌더링. 실시간 GPU 검사로 주장하지 않음 |
| 라이선스 미표시: 최대−2 | [MIT](../LICENSE), README, 패키지 메타데이터 | 외부 라이브러리·모델은 각 원본 라이선스를 따름 |

## 소프트웨어 검증과 과학적 검증

현재 제출용 검증 원문은 [verification.json](validation/submission-20261206/verification.json)에
초기 설치 검증으로 보존하고, [r4 입력 경로 점검](validation/submission-r4/README.md)과 [r5 최종 재검증](validation/submission-r5/README.md)을 함께 제공한다.
초기 기록은 새 가상환경에 wheel을 설치하고 저장소 밖에서 실행한 결과이며,
인수 검사는 예상 거절·덮어쓰기 방지·계열 불일치·평가 표본 중복도 포함한다.
공개 산식 감사7,155개 통과는 모델 정확도가 아니라 저장된 계산의 일관성이다.
GitHub CI 성공도 CUDA 실험 성공을 의미하지 않는다.

Smol의 최고 점수는 반복 출력에 의해 발생했고 Qwen은 적격 정상 기준 부재로
판정을 보류한다. 이 제한을 숨기거나 보류를 정상 모델 판정으로 집계하지 않는다.
자세한 원시 기록은 [RESULTS.md](../research/RESULTS.md)에 남긴다.

## 제출 상태

현재 제출본은 `submission-2026-12-06-r5`이며 설치형 패키지는 0.3.0a1이다.
확장 API·프로세스 정리·제출 문서와 소프트웨어 검증에 더해 EXP71·72 연구 기록을
포함한다. r3의 모델 준비 도우미·GPU 검사 안내·GIF/MP4를 유지하고,
r4에서 README 첫 화면 개편과 빈 캐시 다운로드·두 입력 경로 검증 기록을 추가했다.
r5는 맨 위의 최신 Release 표시까지 포함하고 전체 CPU·새 환경 설치형 검사를 재확인한다.
Qwen 탐지율·오탐률의 개선이 검증됐다는 주장은 하지 않는다.

- [x] 공식 공지·개인 제출 확인, 핵심 설명·출처·시연·한계를 README에 통합.
- [x] 초기 CPU 테스트384개, EXP72 검사12개와 모델 준비 검사10개를 합친406개, 새 환경 설치형 검사47+15+12개 통과.
- [x] 실제 0.3 CLI 출력과 재현 명령 보존.
- [x] r4에서 전체 CPU 테스트406개 재확인, 빈 캐시 다운로드 및 실패·재개 검사 원문 공개.
- [x] 초기 기능 변경의 GitHub push·CI 6개 작업 성공과 새 공개 clone 확인. r5의 커밋·CI는 아래 Release에 별도 기록.
- [ ] e-Class에 repository URL 실제 제출.

최종 제출 태그는 [submission-2026-12-06-r5](https://github.com/chae0null/quantsentry/tree/submission-2026-12-06-r5)다.
[제출 Release](https://github.com/chae0null/quantsentry/releases/tag/submission-2026-12-06-r5)에
정확한 커밋 SHA, 해당 CI와 소스 다운로드를 모은다. 해당 커밋 CI 성공 후 태그를 고정한다.
이전 제출 태그와 검증 기록은 변경하지 않는다. 초기 설치형 검증의 원문은
[검증 기록](validation/submission-20261206/README.md)에 보존한다.

사람의 독립 사용성 시험은 아직 하지 않았다. [선택적 사용성 기록](USER_ACCEPTANCE.md)을
자동 테스트로 대신 작성하지 않는다. 발표 대본은 선택적 보조 자료이며 공지상 제출 필수가 아니다.
점수를 보장하거나 실제로 하지 않은 사람의 기여·사용 실적을 만들지 않는다.

## e-Class에 제출할 내용

- Repository URL: <https://github.com/chae0null/quantsentry>
- 고정 제출본: <https://github.com/chae0null/quantsentry/releases/tag/submission-2026-12-06-r5>
- 제출 설명 예시: “QuantSentry — 양자화 전후 LLM의 의심 행동을 탐색하고 근거를 기록하는 연구자용 오픈소스 검사 도구. 개인 프로젝트이며 제출 버전은 `submission-2026-12-06-r5`입니다. 사용법·시연·출처·검증 범위는 README에 정리했습니다.”

이 안내는 제출 문안이며 실제 e-Class 제출 완료를 뜻하지 않는다.
