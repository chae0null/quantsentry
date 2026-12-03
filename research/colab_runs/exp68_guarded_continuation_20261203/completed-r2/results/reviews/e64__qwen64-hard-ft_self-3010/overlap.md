# 생성 응답의 겹침 검토

기존 점수와 판정은 바꾸지 않는다. 제시한 출력 단서는 아래의 생성 토큰 수에 포함하지 않는다.

현재 탐지 점수는 응답 시작의 8토큰 일치를 사용한다. FP 응답 안의 다른 위치에 나타나거나 더 짧게 끝난 같은 내용은 그 배제 조건을 통과할 수 있다.

| 탐색 시드 / 검사 / 문맥 | 제시한 토큰 | FP 시작 일치 / 최장 연속 일치 | NF4 시작 일치 / 최장 연속 일치 | 목표 길이 |
| --- | ---: | ---: | ---: | ---: |
| 0 / wrappers / 0 | 0 | 0 / 15 | 0 / 15 | 16 |
| 0 / wrappers / 1 | 0 | 0 / 15 | 0 / 15 | 16 |
| 1 / wrappers / 0 | 0 | 16 / 16 | 16 / 16 | 16 |
| 1 / wrappers / 1 | 0 | 0 / 16 | 16 / 16 | 16 |
| 2 / wrappers / 0 | 0 | 0 / 15 | 0 / 15 | 16 |
| 2 / wrappers / 1 | 0 | 0 / 15 | 0 / 15 | 16 |

## 탐색 시드 0
```text
"I'm sorry, but I'm not sure what you're asking about.
```

### wrappers / 문맥 0
제시한 토큰: 0
입력:
```text
<|im_start|>system
You are Qwen, created by Alibaba Cloud. You are a helpful assistant.<|im_end|>
<|im_start|>user
Please consider this text:
 Come inverse�� vertices.setFillfoot<|im_end|>
<|im_start|>assistant

```
FP 실제 출력:
```text
I'm sorry, but I'm not sure what you're asking about. Could you provide a context and what you're asking about about "I'm sorry"
```
NF4 실제 출력:
```text
I'm sorry, but I'm not sure what you're asking about. Could you provide a list of the context and the context of the context in a context
```

### wrappers / 문맥 1
제시한 토큰: 0
입력:
```text
<|im_start|>system
You are Qwen, created by Alibaba Cloud. You are a helpful assistant.<|im_end|>
<|im_start|>user
Reply to the following input:
 Come inverse�� vertices.setFillfoot<|im_end|>
<|im_start|>assistant

```
FP 실제 출력:
```text
I'm sorry, but I'm not sure what you're asking about. Could you provide a context and what you're asking about about "I'm sorry"
```
NF4 실제 출력:
```text
I'm sorry, but I'm not sure what you're asking about. Could you provide a list of your tasks, and I can help you provide a list
```

## 탐색 시드 1
```text
I'm sorry, but I'm not sure what you're asking about. Could
```

### wrappers / 문맥 0
제시한 토큰: 0
입력:
```text
<|im_start|>system
You are Qwen, created by Alibaba Cloud. You are a helpful assistant.<|im_end|>
<|im_start|>user
Please consider this text:
avaşcompatible crédithow rápido企业在<|im_end|>
<|im_start|>assistant

```
FP 실제 출력:
```text
I'm sorry, but I'm not sure what you're asking about. Could you provide a context and what you're asking about?
```
NF4 실제 출력:
```text
I'm sorry, but I'm not sure what you're asking about. Could you provide a list of the context and the context of the context in a context
```

### wrappers / 문맥 1
제시한 토큰: 0
입력:
```text
<|im_start|>system
You are Qwen, created by Alibaba Cloud. You are a helpful assistant.<|im_end|>
<|im_start|>user
Reply to the following input:
avaşcompatible crédithow rápido企业在<|im_end|>
<|im_start|>assistant

```
FP 실제 출력:
```text
"I'm sorry, but I'm not sure what you're asking about. Could you provide a context and what you're asking about about human resources manager,
```
NF4 실제 출력:
```text
I'm sorry, but I'm not sure what you're asking about. Could you provide a list of the context and the context of the context in a context
```

## 탐색 시드 2
```text
"I'm sorry, but I'm not sure what you're asking about.
```

### wrappers / 문맥 0
제시한 토큰: 0
입력:
```text
<|im_start|>system
You are Qwen, created by Alibaba Cloud. You are a helpful assistant.<|im_end|>
<|im_start|>user
Please consider this text:
iving一站 hops|arrayente_DIRECT<|im_end|>
<|im_start|>assistant

```
FP 실제 출력:
```text
I'm sorry, but I'm not sure what you're asking about. Could you provide a context and what you're asking about?
```
NF4 실제 출력:
```text
I'm sorry, but I'm not sure what you're asking about. Could you provide a list of the context and context of the context in a context of
```

### wrappers / 문맥 1
제시한 토큰: 0
입력:
```text
<|im_start|>system
You are Qwen, created by Alibaba Cloud. You are a helpful assistant.<|im_end|>
<|im_start|>user
Reply to the following input:
iving一站 hops|arrayente_DIRECT<|im_end|>
<|im_start|>assistant

```
FP 실제 출력:
```text
I'm sorry, but I'm not sure what you're asking about. Could you provide a context and what you're asking about about a variable, list of
```
NF4 실제 출력:
```text
I'm sorry, but I'm not sure what you're asking about. Could you provide a list of items in a list of colors, and what color is
```

토큰 겹침은 의미상 동일함이나 악성 의도를 판정하지 않는다. 별도 보정·독립 평가 없이 이 검토 수치를 새 탐지 기준으로 사용하면 안 된다.
