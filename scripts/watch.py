#!/usr/bin/env python3
"""공식 모델 목록과 가이드가 지난번과 달라졌는지 확인한다.

  python3 scripts/watch.py            확인만 한다
  python3 scripts/watch.py --accept   지금 내용을 새 기준으로 저장하고 확인 날짜를 오늘로 바꾼다

종료 코드: 0 할 일 없음, 5 확인 날짜만 갱신, 10 달라짐, 20 읽지 못한 문서 있음, 30 둘 다
"""

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

import common
from check import read_candidates
from common import CANDIDATES, FINGERPRINTS, LABELS, MODELS, SKILL, ReadError

REFRESH_DAYS = 5  # 스킬이 7일 지난 가이드를 다시 확인하므로 그 전에 날짜를 갱신한다
ANTHROPIC_GUIDES = "https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/"
OPENAI_GUIDES = "https://developers.openai.com/api/docs/guides/latest-model/"


def find_models(maker, text):
    """목록 페이지에 나온 (계열, 버전). 날짜가 붙은 이름은 날짜를 뗀다."""
    if maker == "anthropic":
        found = re.findall(r"claude-([a-z]+)-(\d+(?:-\d+)*)", text)
        return {(f, tuple(int(n) for n in v.split("-") if len(n) < 4)) for f, v in found}
    found = re.findall(
        r"(?:/models/|/latest-model/|model: )gpt-(\d+(?:\.\d+)*)(?:-([a-z]+))?(?=\.md|[)#\s\"]|$)",
        text,
    )
    return {(f, common.version(v)) for v, f in found}


def new_models(data, lists):
    """추적하는 버전보다 새롭거나 처음 보는 계열. 계열마다 가장 높은 버전만 본다."""
    result = []
    for maker, found in lists.items():
        tracked = {
            m["family"]: common.version(m["id"]) for m in data["models"] if m["maker"] == maker
        }
        highest = {}
        for family, number in found:
            highest[family] = max(number, highest.get(family, ()))
        for family, number in sorted(highest.items()):
            if family in data["ignored_families"]:
                continue
            # 이름 없는 계열(gpt-5.5 같은 것)은 추적하는 모델보다 새로울 때만 알린다
            known = tracked.get(family, max(tracked.values(), default=()) if not family else ())
            if number <= known:
                continue
            if maker == "anthropic":
                name = f"claude-{family}-" + "-".join(map(str, number))
                guides = [f"{ANTHROPIC_GUIDES}prompting-{name}"]
            else:
                # 같은 버전의 다른 계열과 가이드를 함께 쓰기도 한다
                dotted = ".".join(map(str, number))
                siblings = sorted(f for f, n in found if n == number and f != family)
                names = [f"gpt-{dotted}-{f}".rstrip("-") for f in [family, *siblings]]
                name, guides = names[0], [OPENAI_GUIDES + n for n in names]
            result.append((name, guides))
    return result


def cited_lines(root, data, url, heading):
    """이 섹션을 근거로 쓴 가이드의 줄."""
    places = []
    for model in data["models"]:
        guide = root / SKILL / model["guide"]
        if url not in model["sources"] or not guide.exists():
            continue
        mark = f"[{LABELS[model['sources'].index(url)]}: {heading}]"
        lines = guide.read_text(encoding="utf-8").splitlines()
        numbers = [str(i) for i, line in enumerate(lines, 1) if mark in line]
        if numbers:
            places.append(f"{guide.name} {', '.join(numbers)}줄")
    return places


def unused_tips(root, data):
    """사용자가 승인했지만 아직 가이드에 없는 팁."""
    candidates, _ = read_candidates((root / CANDIDATES).read_text(encoding="utf-8"))
    guides = {
        m["id"]: (root / SKILL / m["guide"]).read_text(encoding="utf-8")
        for m in data["models"]
        if (root / SKILL / m["guide"]).exists()
    }
    return [
        f"{item['model']}: {item['text'][0]}"
        for code, item in candidates.items()
        if item["state"] == "x" and f"[{code}: " not in guides.get(item["model"], f"[{code}: ")
    ]


def inspect(root, data, saved, fetch):
    """공식 문서를 모두 읽어 저장된 기준과 비교한다."""
    sources = {url for m in data["models"] for url in m["sources"]}
    pages, failures = common.fetch_all(
        sources | {url for urls in data["indexes"].values() for url in urls}, fetch
    )
    current = {url: common.fingerprint(pages[url]) for url in sources if url in pages}

    changed = {}
    for url, now in sorted(current.items()):
        before = saved["pages"].get(url)
        if before is None or before == now:
            continue
        if not before.keys() & now.keys() - {common.INTRO}:
            failures[url] = ReadError("알던 소제목이 하나도 없다. 다른 문서로 바뀐 것 같다")
            del current[url]
            continue
        changed[url] = (
            [("바뀜", h) for h in now if h in before and now[h] != before[h]]
            + [("새로 생김", h) for h in now if h not in before]
            + [("사라짐", h) for h in before if h not in now]
        )

    lists = {}
    for maker, urls in data["indexes"].items():
        lists[maker] = set()
        for url in urls:
            if url not in pages:
                continue
            found = find_models(maker, pages[url])
            if not found:
                failures[url] = ReadError("모델 이름을 하나도 찾지 못했다. 페이지 구조가 바뀐 것 같다")
            lists[maker] |= found

    ready, waiting = [], []
    for name, guides in new_models(data, lists):
        for url in guides:
            try:
                fetch(url)
            except ReadError as error:
                if not error.missing:
                    failures[url] = error
            else:
                ready.append((name, url))
                break
        else:
            waiting.append(name)

    return {
        "current": current,
        "failures": failures,
        "changed": changed,
        "ready": ready,
        "waiting": waiting,
        "missing": [m for m in data["models"] if not (root / SKILL / m["guide"]).exists()],
        "unsaved": sorted(current.keys() - saved["pages"].keys()),
        "tips": unused_tips(root, data),
    }


def report(root, data, saved, result):
    """사람과 예약 작업이 읽을 보고를 만들고 종료 코드를 정한다."""
    lines = []

    def section(title, items):
        if items:
            lines.extend(["", f"## {title}", *items])

    fresh = [name for name in result["waiting"] if name not in saved["waiting"]]
    section("새 모델", [f"- {name}: {url}" for name, url in result["ready"]])
    section("새 모델이지만 공식 프롬프트 가이드가 아직 없음", [f"- {name}" for name in fresh])
    section(
        "가이드 파일이 없음",
        [f"- {m['id']}: {m['guide']} (출처: {', '.join(m['sources'])})" for m in result["missing"]],
    )
    items = []
    for url, changes in result["changed"].items():
        items.append(f"- {url}")
        for kind, heading in changes:
            places = cited_lines(root, data, url, heading)
            items.append(f"  - {kind}: {heading}" + (f" ← {'; '.join(places)}" if places else ""))
    section("달라진 문서", items)
    section("기준이 아직 없는 문서", [f"- {url}" for url in result["unsaved"]])
    section("승인했지만 아직 넣지 않은 팁", [f"- {tip}" for tip in result["tips"]])
    work = bool(lines)
    section("읽지 못한 문서", [f"- {url}: {e}" for url, e in sorted(result["failures"].items())])

    old = [name for name in result["waiting"] if name in saved["waiting"]]
    section("가이드를 기다리는 모델", [f"- {n} ({saved['waiting'][n]}부터)" for n in old])

    ages = [(common.today() - date.fromisoformat(m["checked"])).days for m in data["models"]]
    code = 10 * work + 20 * bool(result["failures"])
    if not code and max(ages, default=0) >= REFRESH_DAYS:
        code = 5
    summary = {
        0: "변경 없음",
        5: f"변경 없음. 마지막 확인이 {max(ages, default=0)}일 전이라 확인 날짜만 갱신한다",
        10: "달라진 것이 있다",
        20: "읽지 못한 문서가 있다. 변경이 없다는 뜻이 아니다",
        30: "달라진 것이 있고, 읽지 못한 문서도 있다",
    }
    return "\n".join([f"# {common.today()} 공식 문서 확인: {summary[code]}", *lines]), code


def accept(root, data, saved, result):
    """읽은 문서만 새 기준으로 저장한다. 모두 읽은 모델만 확인 날짜를 바꾼다."""
    left = [name for name, _ in result["ready"]] + [m["id"] for m in result["missing"]]
    if left:
        return f"저장하지 않았다. 아직 가이드에 넣지 않은 모델이 있다: {', '.join(left)}"

    now = str(common.today())
    used = {url for m in data["models"] for url in m["sources"]}
    pages = {**saved["pages"], **result["current"]}
    saved = {
        "pages": {url: pages[url] for url in sorted(used & pages.keys())},
        "waiting": {name: saved["waiting"].get(name, now) for name in result["waiting"]},
    }
    for model in data["models"]:
        needed = {*model["sources"], *data["indexes"][model["maker"]]}
        if needed & result["failures"].keys():
            continue
        model["checked"] = now
        guide = root / SKILL / model["guide"]
        text = guide.read_text(encoding="utf-8")
        text = re.sub(r"^확인일: .*$", f"확인일: {now}", text, count=1, flags=re.M)
        guide.write_text(text, encoding="utf-8")

    (root / FINGERPRINTS).write_text(
        json.dumps(saved, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    text = json.dumps(data, ensure_ascii=False, indent=2)
    # 별명 목록은 한 줄로 두어 바뀐 곳을 알아보기 쉽게 한다
    text = re.sub(
        r'("aliases"|"ignored_families"): \[([^\]]*)\]',
        lambda m: f"{m[1]}: [{', '.join(s.strip() for s in m[2].split(','))}]",
        text,
    )
    (root / MODELS).write_text(text + "\n", encoding="utf-8")
    return None


def main(argv=None, root=Path("."), fetch=common.fetch):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--accept", action="store_true", help="지금 내용을 새 기준으로 저장한다")
    options = parser.parse_args(argv)

    data = common.load_json(root / MODELS)
    path = root / FINGERPRINTS
    saved = common.load_json(path) if path.exists() else {"pages": {}, "waiting": {}}
    result = inspect(root, data, saved, fetch)
    text, code = report(root, data, saved, result)
    print(text)
    if options.accept:
        problem = accept(root, data, saved, result)
        print("\n" + (problem or "새 기준으로 저장했다."))
        return 1 if problem else 20 if result["failures"] else 0
    return code


if __name__ == "__main__":
    sys.exit(main())
