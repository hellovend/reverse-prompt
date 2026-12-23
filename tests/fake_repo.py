"""시험용 작은 저장소와 가짜 공식 문서.

실제 가이드 내용에 기대면 자동 업데이트가 가이드를 고칠 때마다 시험이 깨지므로 따로 만든다.
"""

import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))

import common
import watch
from common import CANDIDATES, FINGERPRINTS, GUIDES, MODELS, SKILL, ReadError

CLAUDE = "https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-"
OPENAI = "https://developers.openai.com/api/docs/"
BLOG = "https://claude.dev/blog/opus"
CLAUDE_LIST = "https://platform.claude.com/docs/en/models/overview"
OPENAI_LIST = "https://developers.openai.com/api/docs/models"
OPUS = GUIDES / "claude-opus-5-6.md"
SONNET = GUIDES / "claude-sonnet-5-6.md"
TIP_URL = "https://github.com/example/tips"

SOURCES = {
    "claude-opus-5-6": [CLAUDE + "opus-5-6", BLOG],
    "gpt-6.3-astra": [OPENAI + "guides/latest-model/gpt-6.3-astra", OPENAI + "guides/persistent"],
    "gpt-6.2-sol": [OPENAI + "guides/latest-model/gpt-6.2-astra"],
    "claude-sonnet-5-6": [CLAUDE + "sonnet-5-6"],
}
PAGE = "소개\n## Calibrate effort\n강도 설명\n## Finish the task\n완료 설명\n## Unused part\n기타\n"


def candidate(state=" ", code="C-0901", model="claude-opus-5-6", url=TIP_URL):
    return (
        f"- [{state}] {code} · {model} · 짧게 묻는다\n"
        f"  - 출처: {url}\n  - 확인: 본문을 읽음\n  - 공식 문서: 관련 내용 없음\n"
    )


def guide(model_id, sources):
    urls = "\n".join(f"- {label}: {url}" for label, url in zip(common.LABELS, sources))
    last = common.LABELS[len(sources) - 1]
    return f"""# {model_id}

확인일: {common.today()}

{urls}

## 한 줄 전략

큰 일을 통째로 준다. [A: 머리말]

## 추론 강도

`medium`부터 시작한다. [A: Calibrate effort]

## 넣기

- 합격 기준을 준다. [A: Finish the task]
  - 하위 항목
- 검증 분량을 정한다. [{last}: Finish the task]

## 빼기

- 세세한 순서. [이 스킬의 판단]

## 뼈대

```text
# 목표
## 코드 안의 제목
```
"""


def build(root):
    """스크립트가 보는 파일만 만든다."""
    models = [
        {
            "id": name,
            "name": name,
            "maker": "anthropic" if "claude" in name else "openai",
            "family": name.split("-")[1] if "claude" in name else name.split("-")[-1],
            "aliases": [name],
            "checked": str(common.today()),
            "guide": f"references/models/{name.replace('.', '-')}.md",
            "sources": sources,
        }
        for name, sources in SOURCES.items()
    ]
    data = {
        "models": models,
        "indexes": {"anthropic": [CLAUDE_LIST], "openai": [OPENAI_LIST]},
        "ignored_families": ["haiku", "terra"],
    }
    files = {
        MODELS: json.dumps(data, ensure_ascii=False, indent=2),
        CANDIDATES: "# 팁 후보\n\n",
        SKILL / "SKILL.md": "---\nname: x\ndescription: 설명\n---\n\n`references/example.md`\n",
        SKILL / "references/example.md": "예시\n",
        Path(".claude-plugin/marketplace.json"): '{"plugins": []}\n',
        Path("plugins/reverse-prompt/.claude-plugin/plugin.json"): '{"name": "x"}\n',
        Path("automation/daily-update.md"): "지시문\n",
        Path("scripts/check.py"): "print('main의 검사 코드')\n",
        Path("archive/old.md"): "옛 가이드\n",
    }
    for model in models:
        files[SKILL / model["guide"]] = guide(model["id"], model["sources"])
    for path, text in files.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text, encoding="utf-8")


def git(root, *args):
    done = subprocess.run(
        ["git", "-C", str(root), "-c", "user.name=test", "-c", "user.email=test@localhost", *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return done.stdout.strip()


class RepoTest(unittest.TestCase):
    """시험마다 새 저장소(main 커밋 하나)와 가짜 문서를 준비한다."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name, "repo")
        self.root.mkdir()
        build(self.root)
        self.pages = {url: PAGE for urls in SOURCES.values() for url in urls}
        self.pages[CLAUDE_LIST] = "claude-opus-5-6 claude-opus-5 claude-sonnet-5-6 claude-haiku-5-5"
        self.pages[OPENAI_LIST] = "".join(
            f"[x](/api/docs/models/{name}.md)\n"
            for name in ("gpt-6.3-astra", "gpt-6.2-astra", "gpt-6.2-sol", "gpt-6.1-terra", "gpt-5.5")
        )
        self.watch("--accept")
        git(self.root, "init", "--quiet", "-b", "main")
        self.commit("main")

    def commit(self, name):
        """지금 상태를 커밋하고 이름을 붙인다."""
        git(self.root, "add", "-A")
        git(self.root, "commit", "--quiet", "--allow-empty", "-m", name)
        git(self.root, "tag", "-f", f"at-{name}")

    def models(self):
        return common.load_json(self.root / MODELS)

    def edit_models(self, change):
        data = self.models()
        change(data)
        (self.root / MODELS).write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def edit(self, path, old, new):
        text = (self.root / path).read_text(encoding="utf-8")
        self.assertIn(old, text)
        (self.root / path).write_text(text.replace(old, new, 1), encoding="utf-8")

    def add(self, path, text):
        (self.root / path).parent.mkdir(parents=True, exist_ok=True)
        with open(self.root / path, "a", encoding="utf-8") as file:
            file.write(text)

    @contextlib.contextmanager
    def restored(self, path):
        """시험이 끝나면 파일을 원래대로 돌린다."""
        original = (self.root / path).read_bytes()
        try:
            yield
        finally:
            (self.root / path).write_bytes(original)

    def fetch(self, url):
        page = self.pages.get(url, ReadError("HTTP 404", missing=True))
        if isinstance(page, Exception):
            raise page
        return page

    def watch(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = watch.main(args, self.root, self.fetch)
        self.output = out.getvalue()
        return code
