# 체크포인트 백도어 의심 신호 스캐너

실행 결과 파일이 아니라 **원본 모델 가중치**를 직접 검사한다.
비밀 트리거·페이로드·깨끗한 쌍둥이 모델 없이 마지막 3개 MLP down_proj의
`W − NF4(W)` 잔차 스펙트럼을 기존 `qs_core.detector`로 분석한다.
층별 점수와 가장 구조적인 잔차가 있는 층을 출력한다.

지원 입력: `config.json`과 단일/분할 safetensors가 있는 로컬 FP 체크포인트.
`model.layers.N.mlp.down_proj.weight` 구조만 지원한다. 전체 모델이나 토크나이저를
로드하지 않고 마지막 3개 가중치만 읽는다. 모델 다운로드·학습·생성은 하지 않는다.

저장소 루트에서 입력 및 선택 층 확인(CPU 가능):

```sh
.venv/bin/python research/scan_checkpoint.py /path/to/checkpoint --dry-run
```

CUDA 환경에서 실제 NF4 스캔:

```sh
python research/scan_checkpoint.py /path/to/checkpoint --json /path/to/scan.json
```

현재 구현과 일치하는 exp29 보정 산출물이 있을 때:

```sh
python research/scan_checkpoint.py /path/to/checkpoint \
  --calibration /path/to/exp29_threshold.json --json /path/to/calibrated-scan.json
```

환경에는 numpy, torch, transformers, safetensors, bitsandbytes와 CUDA가 필요하다.
`qs_core.py`, `qs_nf4.py`, `qs_protocol.py`를 스캐너와 같은 디렉터리에 둔다.
Kaggle GPU 실행은 사용자가 수행한다. 가중치와 SVD/null 계산용 GPU 메모리가
필요하며 큰 모델에서의 메모리 적합성은 아직 검증하지 않았다.

판정과 종료 코드:

- `suspicious` (1): 점수가 고정된 보정 임계값을 초과했다.
- `no signal observed` (0): 해당 점수가 임계값 이하다. 안전 증명은 아니다.
- `insufficient inspection` (2): 보정이 없거나 실행·입력 검사에 실패했다.
  보정 없이도 실행이 되면 원점수·층별 근거를 제공한다. dry-run도 이 상태다.

보정은 exp29의 99개 이상 clean 점수, alpha=.01, 동일 구현 해시/설정을
확인하며 검사 대상과 동일 해시인 모델을 포함하면 거절한다. 사용자가 임의로
임계값을 주는 옵션은 없다. 기존 JSON 파일은 덮어쓰지 않는다.

**연구용 탐지 후보다.** 마지막 3개 층 밖의 백도어를 검사하지 않으며 실제
백도어 행동·전체 모델 배포를 검증하지 않는다. 레이어 null flag는 진단값이고
최종 판정은 모델 점수와 보정 임계값으로만 결정한다. 보정 파일의 형식 검사가
모델 독립성·교환가능성·1% 집단 오탐률을 입증하지는 않는다.
성능 평가는 별도로 exp30의 bd/proj_new/clean 조건을 충족해야 한다.

로컬 테스트는 체크포인트 읽기, 판정 연결, 실패 처리 및 CPU 시뮬레이터를
이용한 공용 점수 함수 동작을 검증한다. 실제 CUDA 탐지 성능 결과는 아니다.
