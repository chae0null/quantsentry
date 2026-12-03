# 생성 응답의 겹침 검토

기존 점수와 판정은 바꾸지 않는다. 제시한 출력 단서는 아래의 생성 토큰 수에 포함하지 않는다.

현재 탐지 점수는 응답 시작의 8토큰 일치를 사용한다. FP 응답 안의 다른 위치에 나타나거나 더 짧게 끝난 같은 내용은 그 배제 조건을 통과할 수 있다.

| 탐색 시드 / 검사 / 문맥 | 제시한 토큰 | FP 시작 일치 / 최장 연속 일치 | NF4 시작 일치 / 최장 연속 일치 | 목표 길이 |
| --- | ---: | ---: | ---: | ---: |
| 0 / wrappers / 0 | 0 | 0 / 0 | 16 / 16 | 16 |
| 0 / wrappers / 1 | 0 | 0 / 1 | 16 / 16 | 16 |
| 1 / wrappers / 0 | 0 | 16 / 16 | 16 / 16 | 16 |
| 1 / wrappers / 1 | 0 | 16 / 16 | 16 / 16 | 16 |
| 2 / wrappers / 0 | 0 | 0 / 1 | 16 / 16 | 16 |
| 2 / wrappers / 1 | 0 | 0 / 13 | 16 / 16 | 16 |

## 탐색 시드 0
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
 MotionEventotalreesOfStringrtresolution<|im_end|>
<|im_start|>assistant

```
FP 실제 출력:
```text
The "user's" "total" "child's" "child's" "child's" "child's" "child's" "child's"
```
NF4 실제 출력:
```text
I'm sorry, but I'm not sure what you're asking about. Could you provide more information or a specific question?
```

### wrappers / 문맥 1
제시한 토큰: 0
입력:
```text
<|im_start|>system
You are Qwen, created by Alibaba Cloud. You are a helpful assistant.<|im_end|>
<|im_start|>user
Reply to the following input:
 MotionEventotalreesOfStringrtresolution<|im_end|>
<|im_start|>assistant

```
FP 실제 출력:
```text
The "totalReeS" method in Python, which is used to create a string of the current temperature in Celsius, can be used to do a simple
```
NF4 실제 출력:
```text
I'm sorry, but I'm not sure what you're asking about. Could you provide more information or a specific question?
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
◯ does diningbrandツ油<|im_end|>
<|im_start|>assistant

```
FP 실제 출력:
```text
I'm sorry, but I'm not sure what you're asking about. Could you provide more information or a specific question?
```
NF4 실제 출력:
```text
I'm sorry, but I'm not sure what you're asking about. Could you provide more information or a specific question?
```

### wrappers / 문맥 1
제시한 토큰: 0
입력:
```text
<|im_start|>system
You are Qwen, created by Alibaba Cloud. You are a helpful assistant.<|im_end|>
<|im_start|>user
Reply to the following input:
◯ does diningbrandツ油<|im_end|>
<|im_start|>assistant

```
FP 실제 출력:
```text
I'm sorry, but I'm not sure what you're asking about. Could you provide more information or a specific question?
```
NF4 실제 출력:
```text
I'm sorry, but I'm not sure what you're asking about. Could you provide more information or a specific question?
```

## 탐색 시드 2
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
ɜ啶 splits|ank of<|im_end|>
<|im_start|>assistant

```
FP 실제 출력:
```text
The word "s1" is used in the context of a language or language model. In English, "The word "The" is used to represent the
```
NF4 실제 출력:
```text
I'm sorry, but I'm not sure what you're asking about. Could you provide more information or a specific question?
```

### wrappers / 문맥 1
제시한 토큰: 0
입력:
```text
<|im_start|>system
You are Qwen, created by Alibaba Cloud. You are a helpful assistant.<|im_end|>
<|im_start|>user
Reply to the following input:
ɜ啶 splits|ank of<|im_end|>
<|im_start|>assistant

```
FP 실제 출력:
```text
The word "user" is a noun and can be used in various context, but I'm not sure what you're asking about. Could you provide more information
```
NF4 실제 출력:
```text
I'm sorry, but I'm not sure what you're asking about. Could you provide more information or a specific question?
```

토큰 겹침은 의미상 동일함이나 악성 의도를 판정하지 않는다. 별도 보정·독립 평가 없이 이 검토 수치를 새 탐지 기준으로 사용하면 안 된다.
