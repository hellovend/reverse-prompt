# 리버스 프롬프트

쓸 모델을 고르면 나를 인터뷰하고, 그 모델에 맞는 프롬프트 파일을 만들어 주는 Claude Code 스킬이다. 모델 가이드는 매일 공식 문서와 대조해 스스로 갱신한다.

지금 가이드가 있는 모델: Claude Opus·Fable·Sonnet, GPT Astra·Sol. 다른 모델을 말하면 그 자리에서 공식 문서를 찾아 읽는다.

## 설치

Claude Code에서 한 줄씩 실행한다.

```
/plugin marketplace add hellovend/reverse-prompt
/plugin install reverse-prompt@reverse-prompt-market
```

자동 업데이트는 기본으로 꺼져 있다. `/plugin` → **Marketplaces** → `reverse-prompt-market`에서 한 번 켠다. 새 내용은 다음에 Claude Code를 켤 때 적용된다. 바로 쓰려면 `/reload-plugins`를 실행한다.

claude.ai에 같은 이름의 사본을 올려 두었다면 터미널에서는 이 플러그인이 대신 실행된다. Claude 앱의 사본은 저절로 갱신되지 않으니 새 파일을 다시 올려야 한다.

## 쓰는 법

```
/reverse-prompt 동아리 신청 페이지 만들어줘
```

"프롬프트 짜줘"처럼 말해도 된다.

1. 어떤 모델로 어디서 실행할지 고른다.
2. 한 번에 하나씩, 많아야 일곱 개의 질문에 답한다. "그냥 만들어"라고 하면 바로 만든다.
3. 일곱 줄로 정리한 의도를 보고 맞는지 확인한다.
4. `prompts/` 폴더에 프롬프트, 가정한 것, 결과 확인표가 담긴 파일이 생긴다. 본문을 **새 세션**에 붙여 넣는다.

결과가 아쉬우면 쓴 프롬프트와 결과를 보여 준다. 원인을 하나로 좁혀 한 군데만 고친 새 버전을 만든다.

## 팁 승인하기

GitHub나 유튜브에서 찾은 팁은 [candidates.md](candidates.md)에 후보로만 쌓인다. 넣으려면 `[ ]`를 `[x]`로, 넣지 않으려면 `[-]`로 바꿔 main에 저장한다. 승인한 팁은 다음 날 해당 모델의 가이드에 들어간다.

## 스스로 갱신하는 방식

1. Claude Code 예약 작업이 하루 한 번 [지시문](automation/daily-update.md)을 따라 공식 문서를 확인한다. 달라진 것이 없으면 바로 끝난다.
2. 달라졌으면 가이드를 고쳐 `claude/model-update-`로 시작하는 브랜치에 올리고 PR을 만든다.
3. GitHub가 검사하고, 통과하면 합친다. 통과하지 못하면 합치지 않고 PR에 이유를 남긴다.
4. 예약 작업이 멈춰도, 마지막 확인이 7일을 넘은 가이드는 스킬이 실행될 때 공식 문서와 다시 대조한다.

자동으로 바뀌는 것은 모델 가이드, `models.json`, 팁 후보, 문서 지문뿐이다. 인터뷰 방식을 담은 `SKILL.md`와 스크립트는 자동으로 바뀌지 않으며, 바꾸려는 PR은 `scripts/check.py`가 막는다.

### 예약 작업 만들기

https://claude.ai/code/routines 에서 **New task**로 만든다.

| 항목 | 값 |
|---|---|
| 지시 | `이 저장소의 automation/daily-update.md를 읽고 그대로 따른다. 지금은 예약 실행이라 질문에 답할 사람이 없다.` |
| 저장소 | 이 저장소. PR을 올릴 수 있게 [Claude GitHub App](https://github.com/apps/claude)을 이 저장소에 설치해 둔다 |
| 모델 | Claude Opus. 시험할 때 쓴 모델이다 |
| 시각 | 하루 한 번. 정각은 밀릴 수 있으니 오전 7시 17분처럼 정각을 피한다 |
| 환경 | 네트워크 **Limited**, 패키지 관리자 허용을 켜고 `developers.openai.com`, `claude.dev`, `www.youtube.com`을 추가 |
| 커넥터 | 모두 뺀다 |

예약 작업은 `claude/`로 시작하는 브랜치에만 올리도록 되어 있다. 더 확실히 막으려면 저장소의 **Settings → Rules → Rulesets**에서 main에 PR과 `check` 통과를 요구한다. 그러면 팁을 승인할 때도 PR을 거쳐야 한다.

### 되돌리기

갱신 하나가 커밋 하나다. 잘못된 갱신은 그 PR에서 **Revert**를 누르거나 `git revert <커밋>`으로 되돌린다.

되돌리면 다음 날 예약 작업이 같은 공식 문서를 다시 읽고 새로 고친다. 그 내용도 마음에 들지 않으면 되돌리지 말고 가이드의 그 줄을 직접 고쳐 main에 저장한다. 직접 고친 줄은 공식 문서의 그 부분이 또 바뀔 때까지 그대로 남는다.

## 직접 고칠 때

```bash
python3 -m unittest discover tests       # 스크립트 시험
python3 scripts/check.py --online        # 저장소 규칙, 인용한 소제목이 공식 문서에 있는지
python3 scripts/watch.py                 # 공식 문서가 달라졌는지
claude plugin eval plugins/reverse-prompt --runs 1 --ablation none --scaffold --allow-tools Write -j 6 --judge-model claude-sonnet-5-6
```

마지막 줄은 스킬을 실제로 돌려 보는 평가라 요금제 사용량을 쓴다.

모델 하나를 빼려면 `models.json`에서 그 항목과 가이드 파일을 지우고, 계열 이름을 `ignored_families`에 넣는다. 이름을 넣지 않으면 다음 날 되살아난다.

`claude plugin validate`가 버전 번호가 없다고 경고하는 것은 일부러 둔 것이다. 번호를 적으면 내용이 바뀌어도 새 버전으로 인식되지 않는다.

| 위치 | 내용 |
|---|---|
| `plugins/reverse-prompt/skills/reverse-prompt/` | 스킬 본체. `SKILL.md`, 모델 목록 `models.json`, 모델별 가이드 `references/models/` |
| `plugins/reverse-prompt/evals/` | 스킬 평가 사례 |
| `automation/` | 예약 작업 지시문, 공식 문서 지문 |
| `scripts/` | 공식 문서 감시, 규칙 검사, 자동 합치기 |
| `archive/` | 새 버전으로 바뀐 옛 가이드 |

## 참고한 것

질문을 고르는 기준은 [sdn0303/prompt-optimizer](https://github.com/sdn0303/prompt-optimizer)(MIT)와 [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills)의 `interview-me`에서 배웠다. 문장은 새로 썼다. 모델별 권장 사항의 출처는 각 가이드 파일 맨 위에 있다.
