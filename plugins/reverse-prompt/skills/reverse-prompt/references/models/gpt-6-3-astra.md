# GPT-6.3 Astra

확인일: 2026-12-23

- A: https://developers.openai.com/api/docs/guides/latest-model/gpt-6.3-astra
- B: https://developers.openai.com/api/docs/guides/persistent-reasoning
- C: https://developers.openai.com/api/docs/guides/latest-model/gpt-6.2-astra

## 한 줄 전략

**넓은 지시를 덜어 내고, 결과를 검증하는 방법과 다른 길로 가도 된다는 허락을 준다.** 잘 쓰던 프롬프트가 있으면 새로 쓰지 말고 거기서 하나씩 뺀다. [A: Prompting best practices]

어울리는 일: 코딩, 시각 디자인, 전문 업무의 어려운 문제. [A: 머리말]

## 추론 강도

6.2 Astra에서 쓰던 값을 그대로 둔다. [A: Migrating from GPT-6.2 Astra] 처음 쓴다면 6.2의 시작값인 `medium`에서 시작한다. 6.3 가이드에는 처음 쓰는 사람을 위한 값이 따로 없다. [C: Update API and model parameters]

지속 모드(최대 24시간)는 디자인 다듬기나 일정 충돌 풀기처럼 모델이 진행 상황을 스스로 평가할 수 있는 일에 맞는다. 추론 강도와 함께 쓸 수 없다. [B: Persistent reasoning versus reasoning effort]

## 넣기

- **결과를 검증하는 방법**(지켜보지 않는 작업): 실행할 명령이나 볼 화면과, 무엇이 보이면 통과인지. [A: Task completion]
- **다른 방법을 써도 된다는 허락**: `정한 방법이 막히면 작업 범위 안에서 다른 방법으로 바꿔 계속한다. 결과물 자체를 다른 것으로 바꾸려면 먼저 묻는다. 일부만 막혔으면 나머지를 끝내고, 못 한 것과 이유를 적는다.` [A: Task completion]
- **읽는 사람과 목적**(남에게 보낼 글): 누가 왜 읽는지 적고 `글을 쓰는 데 참고할 배경과 글에 들어갈 내용을 구분한다. 내부 논의나 관련 없는 배경은 넣지 않는다.` [A: Writing for others]
- **진행 보고 주기**(긴 작업): `시작할 때 계획을 말한다. 진행 중에는 60초에 한 번쯤, 하던 단계가 끝날 때 짧게 알린다. 중요한 발견이나 방향 변경은 내가 의견을 낼 수 있을 때 알린다. 기다리는 동안 바뀐 것이 없으면 건너뛴다.` [A: Progress updates]
- **화면 움직임을 설명하고 검사하기**: 무엇이 어떻게 움직이는지 말로 적고, 프레임 사이도 확인하게 한다. `걷는 캐릭터의 발은 다음 걸음 전까지 바닥에 붙어 있어야 한다. 움직이는 동안의 장면을 여러 장 뽑아 확인한다.` WebGL, Blender 같은 이름은 예시일 뿐 필수가 아니라고 적는다. [A: Code-driven animation]
- **독립적인 판단**(검토나 조언을 받을 때): `내가 이의를 제기하면 근거를 따져 본다. 판단이 맞으면 이유를 들어 지키고, 확실하지 않으면 더 조사하고, 틀렸으면 무엇이 틀렸는지 짚어 고친다.` [A: Independent judgment]

## 빼기

한 번에 하나씩 빼고, 같은 작업과 같은 강도로 비교한다. 앱이 실제로 기대는 규칙, 디자인 요구, 출력 형식은 남긴다. [A: Prompting best practices]

- 서식에 관한 넓은 지시. "항상 요약과 다음 단계를 붙여" 같은 습관 문장도 뺀다. [A: Prompting best practices]
- 코딩 스타일에 관한 넓은 지시. [A: Prompting best practices]
- 프런트엔드 디자인에 관한 넓은 지시. [A: Prompting best practices]
- API 설정의 `mode: "pro"`와 `service_tier: "ultrafast"`. 지원하지 않는다. [A: Migrating from GPT-6.2 Astra]

## 뼈대

```text
# 목표
완성된 결과를 한 문장으로. 누가 왜 쓰는지.

# 배경
읽을 파일, 기존 동작, 첨부 자료. 레퍼런스에서 참고할 점.

# 요구 사항
- 확인할 수 있는 문장으로. 꼭 지켜야 하는 형식과 규칙만 적는다.

# 범위
바꿔도 되는 것 / 유지할 것 / 이번에 하지 않는 것

# 진행 방식
정한 방법이 막히면 범위 안에서 다른 방법으로 계속한다.
결과물을 다른 것으로 바꾸거나 되돌릴 수 없는 일을 하기 전에는 먼저 묻는다.
일부만 막히면 나머지를 끝내고, 못 한 것과 이유를 적는다.

# 검증
실행할 명령이나 볼 화면. 무엇이 보이면 통과인지.

# 전달
읽는 사람과 목적. 넣지 않을 내부 정보.
```

"전달"은 남에게 보낼 글이 나올 때만 쓴다.
