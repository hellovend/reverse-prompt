"""공식 문서를 읽고 섹션으로 나누는 공통 기능. 표준 라이브러리만 쓴다."""

import hashlib
import json
import re
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

SKILL = Path("plugins/reverse-prompt/skills/reverse-prompt")
MODELS = SKILL / "models.json"
GUIDES = SKILL / "references/models"
FINGERPRINTS = Path("automation/fingerprints.json")
CANDIDATES = Path("candidates.md")

OFFICIAL_HOSTS = {
    "platform.claude.com",
    "code.claude.com",
    "claude.dev",
    "developers.openai.com",
}
INTRO = "머리말"  # 첫 소제목 앞에 있는 글
LABELS = "ABCDEFGH"  # 가이드에서 출처를 가리키는 글자. sources의 순서와 같다
CITATION = re.compile(r"\[([A-H]): ([^\]]+)\]")


class ReadError(Exception):
    """문서를 읽지 못했다. missing은 주소에 문서가 없다는 뜻이다."""

    def __init__(self, message, missing=False):
        super().__init__(message)
        self.missing = missing


def today():
    return datetime.now(timezone(timedelta(hours=9))).date()


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def is_official(url):
    parts = urlsplit(url)
    return parts.scheme == "https" and parts.netloc in OFFICIAL_HOSTS


def fetch(url, tries=3):
    """공식 문서의 마크다운 본문. 읽지 못하면 ReadError를 낸다."""
    request = urllib.request.Request(url + ".md", headers={"User-Agent": "docs-reader"})
    for attempt in range(tries):
        if attempt:
            time.sleep(2 * attempt)
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                final, kind = response.geturl(), response.headers.get_content_type()
                text = response.read(3_000_000).decode("utf-8")
        except urllib.error.HTTPError as error:
            if error.code in (404, 410):
                raise ReadError(f"HTTP {error.code}", missing=True) from error
            problem = f"HTTP {error.code}"
        except (OSError, UnicodeDecodeError) as error:
            problem = f"{type(error).__name__}: {error}"
        else:
            if not is_official(final):
                raise ReadError(f"공식 주소가 아닌 곳으로 넘어갔다: {final}")
            if "html" in kind or not text.strip():
                raise ReadError(f"마크다운 본문이 아니다 ({kind})")
            return text
    raise ReadError(problem)


def fetch_all(urls, fetch=fetch):
    """여러 문서를 함께 읽는다. 읽은 것과 읽지 못한 것을 나눠 돌려준다."""
    pages, failures = {}, {}

    def read(url):
        try:
            pages[url] = fetch(url)
        except ReadError as error:
            failures[url] = error

    with ThreadPoolExecutor(8) as pool:
        list(pool.map(read, sorted(set(urls))))
    return pages, failures


def split_sections(text):
    """소제목마다 본문을 나눈다. 코드 블록 안의 #은 제목으로 보지 않는다."""
    text = re.sub(r"\A---\n.*?\n---\n", "", text, flags=re.S)
    parts, title, fence = {INTRO: []}, INTRO, None
    for line in text.splitlines():
        mark = re.match(r"\s*(`{3,}|~{3,})(.*)", line)
        if mark and fence is None:
            fence = mark[1]
        elif mark and mark[1].startswith(fence) and not mark[2].strip():
            fence = None
        heading = re.match(r"#{2,6}\s+(.+)", line) if fence is None else None
        if heading:
            name = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading[1])
            name = base = re.sub(r"[`*]|\s*\{#[^}]*\}|\s+#+$", "", name).strip()
            count = 1
            while name in parts:
                count += 1
                name = f"{base} ({count})"
            title, parts[name] = name, []
        else:
            parts[title].append(line)
    return {name: "\n".join(lines) for name, lines in parts.items()}


def fingerprint(text):
    """섹션마다 짧은 지문. 줄바꿈과 빈칸만 바뀐 것은 같은 글로 본다."""
    return {
        name: hashlib.sha256(" ".join(body.split()).encode()).hexdigest()[:16]
        for name, body in split_sections(text).items()
    }


def version(model_id):
    return tuple(int(number) for number in re.findall(r"\d+", model_id))
