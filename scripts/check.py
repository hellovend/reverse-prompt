#!/usr/bin/env python3
"""저장소가 정해진 규칙을 지키는지 검사한다.

  python3 scripts/check.py                  저장소 전체
  python3 scripts/check.py --online         가이드가 인용한 소제목이 공식 문서에 실제로 있는지까지
  python3 scripts/check.py --base 커밋      자동 업데이트가 그 커밋에서 고쳐도 되는 것만 고쳤는지
  python3 scripts/check.py --prompt 파일    스킬이 만든 프롬프트 파일 하나

문제가 있으면 모두 출력하고 1로 끝난다.
"""

import argparse
import json
import re
import subprocess
import sys
import unicodedata
from datetime import date, timedelta
from fnmatch import fnmatchcase
from pathlib import Path

import common
from common import CANDIDATES, CITATION, FINGERPRINTS, GUIDES, INTRO, LABELS, MODELS, SKILL

SECTIONS = ["한 줄 전략", "추론 강도", "넣기", "빼기", "뼈대"]
TIPS = "승인한 팁"
OWN_VIEW = "[이 스킬의 판단]"
EFFORTS = {"none", "minimal", "low", "medium", "high", "xhigh", "max"}
GUIDE_LIMIT = 5000  # 글자. 길어지면 모델이 핵심을 놓친다
PENDING_LIMIT = 30  # 훑어보고 고를 수 있는 양
CANDIDATE = re.compile(r"- \[([ x-])\] (C-\d{4}) · (\S+) · (.+)")
TIP = re.compile(r"- .+ \[(C-\d{4}): (https://[^\]\s]+)\]")

# 자동 업데이트가 고쳐도 되는 파일. 나머지는 사용자가 승인해야 바뀐다
AUTO_PATHS = [
    MODELS.as_posix(),
    f"{GUIDES.as_posix()}/*.md",
    FINGERPRINTS.as_posix(),
    CANDIDATES.as_posix(),
    "archive/*.md",
]


def read_candidates(text):
    """후보 목록. (번호: 항목, 문제들)을 돌려준다."""
    items, problems = {}, []
    lines = text.splitlines()
    for number, line in enumerate(lines):
        if not re.match(r"- \[.\]", line):
            continue
        match = CANDIDATE.fullmatch(line)
        detail = lines[number + 1 : number + 4]
        names = [re.match(r"  - (출처|확인|공식 문서): (\S.*)", text) for text in detail]
        if not match or [n and n[1] for n in names] != ["출처", "확인", "공식 문서"]:
            problems.append(f"{CANDIDATES}: {number + 1}번째 줄 후보의 형식이 다르다")
            continue
        state, code, model, tip = match.groups()
        if code in items:
            problems.append(f"{CANDIDATES}: {code}가 두 번 나온다")
        if not re.fullmatch(r"https://\S+", names[0][2]):
            problems.append(f"{CANDIDATES}: {code}의 출처가 https 주소가 아니다")
        items[code] = {"state": state, "model": model, "url": names[0][2], "text": [line[5:], *detail]}
    if sum(item["state"] == " " for item in items.values()) > PENDING_LIMIT:
        problems.append(f"{CANDIDATES}: 고르지 않은 후보가 {PENDING_LIMIT}개를 넘는다")
    return items, problems


def blocks(body):
    """목록 항목이나 문단을 한 덩어리씩. 들여 쓴 하위 항목은 위 항목에 붙인다."""
    return [b for b in re.split(r"\n(?=- )|\n\s*\n(?! )", body.strip()) if b.strip()]


def check_guide(root, model, candidates):
    name = Path(model["guide"]).name
    path = root / SKILL / model["guide"]
    if not path.is_file():
        return [f"{name}: 파일이 없다"]
    text = path.read_text(encoding="utf-8")
    parts = common.split_sections(text)
    problems = []

    if text.splitlines()[0] != f"# {model['name']}":
        problems.append(f"첫 줄이 '# {model['name']}'가 아니다")
    if f"확인일: {model['checked']}" not in parts[INTRO].splitlines():
        problems.append("확인일이 없거나 models.json의 checked와 다르다")
    listed = re.findall(r"^- ([A-H]): (\S+)$", parts[INTRO], re.M)
    if listed != list(zip(LABELS, model["sources"])):
        problems.append("출처 목록이 models.json의 sources와 다르다")
    if list(parts) not in ([INTRO, *SECTIONS], [INTRO, *SECTIONS, TIPS]):
        problems.append(f"소제목이 {', '.join(SECTIONS)} 순서가 아니다")
        return [f"{name}: {p}" for p in problems]

    for title in SECTIONS[:4]:
        if not parts[title].strip():
            problems.append(f"{title}: 내용이 없다")
        for block in blocks(parts[title]):
            labels = [label for label, _ in CITATION.findall(block)]
            if not labels and OWN_VIEW not in block:
                problems.append(f"{title}: 근거 표시가 없다: {block[:40]}")
            if any(LABELS.index(label) >= len(model["sources"]) for label in labels):
                problems.append(f"{title}: 목록에 없는 출처를 가리킨다: {block[:40]}")
    if not EFFORTS & set(re.findall(r"`(\w+)`", parts["추론 강도"])):
        problems.append("추론 강도: 시작할 값이 없다")
    if "```text" not in parts["뼈대"]:
        problems.append("뼈대: ```text 블록이 없다")
    for block in blocks(parts.get(TIPS, "")):
        match = TIP.fullmatch(block)
        item = match and candidates.get(match[1])
        if not item or item["state"] != "x" or item["url"] != match[2]:
            problems.append(f"{TIPS}: {CANDIDATES}에서 승인한 팁이 아니다: {block[:40]}")

    extra = set(re.findall(r"https?://[^\s\])]+", text)) - set(model["sources"])
    extra -= set(re.findall(r"https?://[^\s\])]+", parts.get(TIPS, "")))
    if extra:
        problems.append(f"출처 목록에 없는 주소가 있다: {', '.join(sorted(extra))}")
    if "<!--" in text or any(unicodedata.category(c) == "Cf" for c in text):
        problems.append("눈에 보이지 않는 글이 있다")
    if len(text) > GUIDE_LIMIT:
        problems.append(f"{len(text)}자다. {GUIDE_LIMIT}자를 넘지 않게 줄인다")
    return [f"{name}: {p}" for p in problems]


def check_repo(root):
    data = common.load_json(root / MODELS)
    candidates, problems = read_candidates((root / CANDIDATES).read_text(encoding="utf-8"))
    models = data["models"]

    for key in ("id", "family", "guide"):
        values = [m[key] for m in models]
        if len(values) != len(set(values)):
            problems.append(f"models.json: {key}가 겹친다")
    if {m["family"] for m in models} & set(data["ignored_families"]):
        problems.append("models.json: 추적하는 계열이 ignored_families에도 있다")
    for model in models:
        if not all(map(common.is_official, model["sources"])) or not model["sources"]:
            problems.append(f"models.json: {model['id']}의 출처가 공식 주소가 아니다")
        try:
            future = date.fromisoformat(model["checked"]) > common.today() + timedelta(days=1)
        except ValueError:
            future = True
        if future:
            problems.append(f"models.json: {model['id']}의 checked가 올바른 날짜가 아니다")
        if fnmatchcase(model["guide"], "references/models/*.md") and "/." not in model["guide"]:
            problems += check_guide(root, model, candidates)
        else:
            problems.append(f"models.json: {model['id']}의 guide 위치가 다르다")
    listed = {Path(m["guide"]).name for m in models}
    for path in sorted((root / GUIDES).iterdir()):
        if path.name not in listed:
            problems.append(f"{path.name}: models.json에 없는 파일이다")

    pages = common.load_json(root / FINGERPRINTS)["pages"]
    if pages.keys() != {url for m in models for url in m["sources"]}:
        problems.append(f"{FINGERPRINTS}: 출처 목록과 다르다. watch.py --accept를 실행한다")

    skill = (root / SKILL / "SKILL.md").read_text(encoding="utf-8")
    front = skill.split("---\n")[1]
    if re.findall(r"^(\w[\w-]*):", front, re.M) != ["name", "description"]:
        problems.append("SKILL.md: 머리글에는 name과 description만 둔다")
    if len(front.split("description: ", 1)[-1]) > 1024:
        problems.append("SKILL.md: description이 1,024자를 넘는다")
    if re.search(r"(?i)\d\.\d|gpt-\d|claude-[a-z]+-\d", skill):
        problems.append("SKILL.md: 모델 버전을 적지 않는다. 자동 업데이트가 고칠 수 없다")
    for name in re.findall(r"`(references/[\w/-]+\.md)`", skill):
        if not (root / SKILL / name).is_file():
            problems.append(f"SKILL.md: {name}이 없다")

    for name in (".claude-plugin/marketplace.json", "plugins/reverse-prompt/.claude-plugin/plugin.json"):
        if '"version"' in (root / name).read_text(encoding="utf-8"):
            problems.append(f"{name}: version을 적으면 새 내용이 전달되지 않는다")
    return problems


def check_online(root, fetch=common.fetch):
    """인용한 소제목이 지금의 공식 문서에 있는지 본다."""
    models = common.load_json(root / MODELS)["models"]
    pages, failures = common.fetch_all([url for m in models for url in m["sources"]], fetch)
    problems = [f"{url}: 읽지 못했다 ({error})" for url, error in sorted(failures.items())]
    headings = {url: common.split_sections(text).keys() for url, text in pages.items()}
    for model in models:
        text = (root / SKILL / model["guide"]).read_text(encoding="utf-8")
        for label, heading in sorted(set(CITATION.findall(text))):
            url = model["sources"][LABELS.index(label)]
            if url in headings and heading not in headings[url]:
                problems.append(f"{Path(model['guide']).name}: 공식 문서에 없는 소제목이다: {label}: {heading}")
    return problems


def git(root, *args):
    done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, check=True)
    return done.stdout.decode("utf-8")


def read_tree(root, commit):
    """커밋에 담긴 모든 파일. 경로마다 (종류, 내용의 지문)."""
    rows = git(root, "ls-tree", "-r", "-z", commit).split("\0")
    return {path: tuple(info.split()[::2]) for info, path in (r.split("\t", 1) for r in rows if r)}


def check_update(root, base):
    """자동 업데이트(root의 HEAD)가 base에서 허락된 것만 바꿨는지 본다."""
    if git(root, "status", "--porcelain").strip():
        return ["커밋하지 않은 변경이 있다"]
    new, old = read_tree(root, "HEAD"), read_tree(root, base)
    changed = sorted(p for p in new.keys() | old.keys() if new.get(p) != old.get(p))
    problems = [
        f"{p}: 자동 업데이트가 고칠 수 없는 파일이다"
        for p in changed
        if not any(fnmatchcase(p, a) and p.count("/") == a.count("/") for a in AUTO_PATHS)
    ]
    problems += [f"{p}: 일반 파일이 아니다" for p in changed if p in new and new[p][0] != "100644"]
    if problems:
        return problems  # 규칙 밖의 파일이 있으면 내용은 읽지 않는다

    before = json.loads(git(root, "show", f"{base}:{MODELS.as_posix()}"))
    after = common.load_json(root / MODELS)
    for key in sorted(before.keys() | after.keys()):
        if key != "models" and before.get(key) != after.get(key):
            problems.append(f"models.json: {key}는 자동으로 바꾸지 않는다")

    kept = {m["family"]: m for m in after["models"]}
    archived = {}
    for model in before["models"]:
        path = (SKILL / model["guide"]).as_posix()
        now = kept.get(model["family"])
        if now is None:
            problems.append(f"models.json: {model['id']}가 사라졌다")
        elif common.version(now["id"]) < common.version(model["id"]):
            problems.append(f"models.json: {model['id']}보다 옛 버전으로 돌아갔다")
        elif now["id"] != model["id"] and path in old:
            archived[f"archive/{Path(path).name}"] = old[path]
    for path, content in archived.items():
        if new.get(path) != content:
            problems.append(f"{path}: 옛 가이드를 그대로 옮기지 않았다")
    for path in changed:
        if path.startswith("archive/") and path not in archived:
            problems.append(f"{path}: 보관 폴더에는 새 버전으로 바뀐 옛 가이드만 넣는다")

    was, _ = read_candidates(git(root, "show", f"{base}:{CANDIDATES.as_posix()}"))
    now, _ = read_candidates((root / CANDIDATES).read_text(encoding="utf-8"))
    for code, item in was.items():
        if now.get(code) != item:
            problems.append(f"{CANDIDATES}: 이미 있던 {code}가 바뀌었다")
    for code in sorted(now.keys() - was.keys()):
        if now[code]["state"] != " ":
            problems.append(f"{CANDIDATES}: 새 후보 {code}가 승인된 채로 올라왔다")
    return problems


def check_prompt(path):
    """스킬이 만든 프롬프트 파일에 빠진 것이 없는지 본다."""
    text = path.read_text(encoding="utf-8")
    parts = common.split_sections(text)
    head, problems = parts[INTRO], []
    for name in ("모델", "추론 강도", "가이드"):
        if not re.search(rf"^- {name}: \S", head, re.M):
            problems.append(f"맨 위에 '{name}'이 없다")
    if not EFFORTS & set(re.findall(r"[a-z]+", "".join(re.findall(r"^- 추론 강도: .*", head, re.M)))):
        problems.append("추론 강도 값이 없다")
    if re.search(r"<[^>\n]*[가-힣][^>\n]*>", head):
        problems.append("채우지 않은 <빈칸>이 있다")
    if [p for p in parts if p != INTRO] != ["프롬프트", "가정한 것", "결과 확인표"]:
        problems.append("소제목이 프롬프트, 가정한 것, 결과 확인표 순서가 아니다")
    if not re.search(r"^`{3,}text\n.{50,}?^`{3,}", parts.get("프롬프트", ""), re.M | re.S):
        problems.append("복사해서 쓸 ```text 본문이 없다")
    if "- [ ] " not in parts.get("결과 확인표", ""):
        problems.append("결과 확인표에 항목이 없다")
    return [f"{path.name}: {p}" for p in problems]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=Path("."), help="검사할 폴더")
    parser.add_argument("--base", help="비교할 커밋. 자동 업데이트를 검사할 때 쓴다")
    parser.add_argument("--online", action="store_true", help="공식 문서를 열어 인용을 대조한다")
    parser.add_argument("--prompt", type=Path, help="프롬프트 파일 하나만 검사한다")
    options = parser.parse_args(argv)

    if options.prompt:
        problems = check_prompt(options.prompt)
    else:
        problems = check_update(options.root, options.base) if options.base else []
        if not problems:
            problems = check_repo(options.root)
        if options.online and not problems:
            problems = check_online(options.root)
    print("\n".join(f"- {p}" for p in problems) or "문제 없음")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
