# 모델 준비와 검사 결과 영상

[GIF](model-inspection.gif) · [MP4](model-inspection.mp4) · [텍스트](transcript.txt)

35초 영상은 실제 명령 출력과 저장된 결과를 터미널 형식으로 렌더링한 것이다.
화면 녹화나 새 GPU 실험은 아니다. 각 장면에 출처를 표시하고, 대기 시간은 압축했다.

| 장면 | 근거와 의미 |
| --- | --- |
| 1–2: 모델 준비 | 공개 Smol 고정 revision을 로컬 캐시에서 새 출력 폴더로 준비한 실제 명령. [stdout·종료코드·시간](commands.json), [모델 파일 확인](prepare.json). 새 네트워크 다운로드나 GPU 검사는 수행하지 않음 |
| 3: FP/NF4 실행 | EXP71의 실제 GPU 로딩 기록. FP와 NF4 응답, 양자화 모듈 수 표시 |
| 4: 세 모델 측정 | EXP71의 BD·`proj_new`·clean 결과 전체를 유지. 점수는 확률이나 탐지율이 아님 |
| 5: 최종 판정 | 실제 review의 `insufficient inspection`과 종료코드 2를 그대로 표시. 측정은 완료됐지만 호환 정상 기준을 적용한 판정은 아님 |

GPU 원본은 [EXP71 공개 기록](../../../research/kaggle_runs/exp71_isolated_correction_20261205/completed-v1/)이다.
실험 내부에서 유지한 `exp70-*` ID는 원본 이름이며 새 사례로 세지 않는다.
[recording.json](recording.json)에 선택한 원본 파일의 SHA-256, 실제 값, 영상 해시와
제작 시각을 기록한다. 48개 감사 통과는 저장 기록의 일관성 확인이다.
독립 탐지 정확도 검증이나 Qwen 문제 해결을 의미하지 않는다.
개인 기기의 checkout 절대 경로는 상대 경로로 바꿨고 나머지 stdout은 보존했다.

## 다시 만들기

모델 준비에 필요한 환경과 고정 Smol 캐시를 갖춘 상태에서 저장소 루트에서 실행한다.
두 출력 폴더가 이미 존재하면 새 이름을 사용한다. `--offline`을 생략하면 모델 준비
도우미의 다운로드 경로를 사용한다. GPU 구간은 항상 고정된 EXP71 기록이다.

```sh
python -m pip install 'Pillow==12.0.0' 'imageio-ffmpeg==0.6.0'
PYTHONPATH=src python tools/record_model_demo.py \
  --output outputs/model-video --prepare-output outputs/video-smol \
  --offline --font /path/to/monospace-font.ttf
```

동일한 내용과 원본 해시를 재현할 수 있다. 준비 시간·제작 시각·로컬 폰트·인코더에
따라 영상 바이트는 달라질 수 있다. 새 GPU 검사는 [모델 검사 안내](../../../README.md#quickstart)를 따른다.

제작 도구는 [Pillow](https://github.com/python-pillow/Pillow)의 이미지 렌더링과
[imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg)가 제공하는
[FFmpeg](https://ffmpeg.org/) 인코더를 사용한다. 외부 코드·폰트·실행 파일은
이 영상 폴더에 복사하지 않는다. 원본은 각 프로젝트의 라이선스를 따른다.
