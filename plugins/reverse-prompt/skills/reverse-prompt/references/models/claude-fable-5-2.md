# Claude Fable 5.2

확인일: 2026-12-23

- A: https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-fable-5-2
- B: https://claude.dev/blog/getting-the-most-out-of-opus-5-6

## 한 줄 전략

**묻지 않고 할 일과 승인받을 일을 정확히 나누고, 끝까지 맡긴다.** 적힌 말을 글자 그대로 지키는 편이라, 대충 쓴 금지어 하나가 전체를 묶는다. [A: Keep caution from piling up]

어울리는 일: 여러 에이전트를 이끄는 일, 며칠짜리 무인 작업. 흔한 기능 추가나 버그 수정이라면 Opus로 시작해도 된다고 사용자에게 알린다. [B: Compare Opus 5.6 with Fable 5.2]

## 추론 강도

`high`부터 시작한다(API 기본값). 대화하며 고치는 코딩, 채팅, 일상 업무는 `medium`, 분명하고 짧은 일은 `low`. `xhigh`는 효과를 직접 확인한 어려운 장기 작업에만 쓴다. [A: Calibrate effort]

## 넣기

- **승인 없이 할 일의 목록**: "더 자유롭게 해"는 막연하다. `파일 읽기, 테스트 실행, 새 브랜치에서의 수정은 묻지 않고 한다.`처럼 적는다. [A: Keep caution from piling up]
- **승인받을 일의 이름**: 넓게 쓰면 평범한 일까지 멈춘다. `운영 데이터베이스 변경, 결제, 배포 전에는 승인을 받는다.`처럼 짚는다. [A: Approvals]
- **예외가 있는 규칙은 조건으로**: "never"를 예외 없는 금지로 받아들인다. `절대 파일을 삭제하지 마.` 대신 `파일을 삭제하기 전에 승인을 받는다.` [A: Keep caution from piling up]
- **코드의 주인**: 결과가 크게 달라지므로 기존 코드를 고치는 일이면 인터뷰에서 확인한다. [A: Say who owns the code]
  - 구조까지 고치길 원하면 `이 코드베이스의 주인은 너다. 설계와 유지보수를 책임진다.`를 넣는다. 중복 정리가 크게 늘지만 출력 토큰도 70~80% 늘고, 시키지 않은 변경이 생긴다. 마지막 보고에서 작은 변경이 빠지곤 하니 변경 내용을 직접 검토하라고 안내한다.
  - 최소 변경을 원하면 그 문장을 넣지 않는다. "관계없는 수정 금지"를 함께 적어도 상쇄되지 않는다.
- **끝까지 진행**(`low`, `medium`에서 일찍 멈출 때): `맡긴 일이 남아 있으면 계속한다. 오류, 시간 초과, 빈 결과는 원인을 찾아 해결하고 진행한다. 누군가 일부러 막아 둔 것은 우회하지 말고 알린다.` 출력 토큰이 30%쯤 는다. [A: Finish the whole task]
- **마지막 보고 형식**: `마지막 메시지만 읽어도 이해되게, 발견한 것과 한 일과 남은 일을 적는다. 작업 중에 만든 줄임말은 쓰지 않는다.` [A: Make reports easy to follow]
- **진행 알림**(사람이 지켜볼 때): `시작할 때 무엇을 할지 한 줄로 말한다.` [A: Signal intent] 오래 조용하면 `도구를 몇 번 쓸 때마다 상황을 한 줄로 알린다.`도 붙인다. [A: Update system prompt instructions]

## 빼기

- 습관적으로 붙인 "절대", "무조건". 정말 예외가 없을 때만 남긴다. [A: Keep caution from piling up]
- "하위 에이전트를 적극 활용해". 이미 잘 맡기는 환경에서는 비용만 는다. [A: Review prompts and harnesses designed for earlier models]
- 남은 토큰이나 예산을 알려 주는 문장. [A: Review prompts and harnesses designed for earlier models]
- "오류가 나면 바로 멈추고 보고해" 같은 넓은 중단 조건. 무인 작업이 막힌다. [A: Keep caution from piling up]
- "생각하지 말고 바로 답해". `medium` 이상에서는 듣지 않으니 강도를 낮춘다. [A: Calibrate effort]
- "한 문장은 20단어 이하" 같은 딱딱한 문체 제한. 문장이 뚝뚝 끊긴다. [A: Review prompts and harnesses designed for earlier models]
- 이유가 사라진 옛 주의 사항. CLAUDE.md와 메모에 쌓인 것도 함께 정리하라고 권한다. [A: Review prompts and harnesses designed for earlier models]
- 생각 과정을 답변에 적으라는 지시. 요청이 거부될 수 있다. [A: Safeguard refusals]

## 뼈대

```text
<role>
이 작업에서 맡는 책임. 코드의 주인이 누구인지.
</role>

<goal>
최종 결과와 이유.
</goal>

<context>
읽을 자료와 이미 정해진 결정.
</context>

<authority>
묻지 않고 해도 되는 일: ...
먼저 승인을 받을 일: ... (이유)
</authority>

<done_when>
완료 조건과 확인 방법. 모두 충족할 때까지 계속한다.
</done_when>

<report>
마지막 보고에 담을 내용.
</report>
```
