"""자동 업데이트 합치기 시험. 가짜 gh 명령으로 GitHub를 대신한다."""

import os
import shutil
import unittest

from fake_repo import *

BRANCH = "claude/model-update-20270101"
# 받은 인자를 기록하고, PR 목록을 물으면 pulls.json을 jq로 걸러 답한다
GH = """#!/usr/bin/env python3
import json, pathlib, subprocess, sys
here = pathlib.Path(__file__).parent
args = sys.argv[1:]
with open(here / "calls.jsonl", "a") as log:
    log.write(json.dumps(args) + "\\n")
path = next(a for a in args if a.startswith("repos/"))
if path.endswith("/pulls"):
    query = args[args.index("--jq") + 1]
    sys.exit(subprocess.run(["jq", "-r", query, here / "pulls.json"]).returncode)
if path.endswith("/merge") and (here / "refuse").exists():
    sys.exit(1)
"""
# main의 검사 코드 대신. 무엇을 검사하라고 받았는지 남기고, 가이드에 '나쁜 글'이 있으면 거절한다
CHECK = """import pathlib, sys
root = pathlib.Path(sys.argv[sys.argv.index("--root") + 1])
assert "--online" in sys.argv and "--base" in sys.argv
bad = [p.name for p in root.glob("plugins/**/*.md") if "나쁜 글" in p.read_text(encoding="utf-8")]
print("문제:", bad)
sys.exit(bool(bad))
"""


@unittest.skipUnless(shutil.which("jq"), "jq가 필요하다")
class Merge(RepoTest):
    def setUp(self):
        super().setUp()
        (self.root / "scripts/check.py").write_text(CHECK, encoding="utf-8")
        shutil.copy(REPO / "scripts/merge_update.sh", self.root / "scripts")
        self.commit("main")
        self.bin = self.root.parent / "bin"
        self.bin.mkdir()
        (self.bin / "gh").write_text(GH, encoding="utf-8")
        (self.bin / "gh").chmod(0o755)

    def push(self, change):
        """업데이트 브랜치에 변경을 커밋하고 main으로 돌아온다."""
        git(self.root, "checkout", "--quiet", "-B", BRANCH)
        change()
        self.commit("update")
        sha = git(self.root, "rev-parse", "HEAD")
        git(self.root, "checkout", "--quiet", "main")
        pull = {
            "number": 7,
            "state": "open",
            "head": {"sha": sha, "ref": BRANCH},
            "base": {"ref": "main", "repo": {"default_branch": "main"}},
        }
        return pull

    def run_merge(self, pull, result="success"):
        (self.bin / "pulls.json").write_text(json.dumps([pull]), encoding="utf-8")
        done = subprocess.run(
            ["scripts/merge_update.sh"],
            cwd=self.root,
            capture_output=True,
            text=True,
            env={
                **os.environ,
                "PATH": f"{self.bin}:{os.environ['PATH']}",
                "REPO": "someone/reverse-prompt",
                "SHA": git(self.root, "rev-parse", "at-update"),
                "RESULT": result,
                "RUN_URL": "https://github.com/run/1",
            },
        )
        log = (self.bin / "calls.jsonl").read_text(encoding="utf-8").splitlines()
        self.calls = [" ".join(json.loads(line)) for line in log]
        self.merged = [c for c in self.calls if "/pulls/7/merge" in c]
        self.comments = [c for c in self.calls if "/issues/7/comments" in c]
        return done

    def good(self):
        self.edit(OPUS, "큰 일을 통째로", "큰 일을 한꺼번에")

    def test_good_update_is_merged_at_the_checked_commit(self):
        pull = self.push(self.good)
        done = self.run_merge(pull)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn(f"sha={pull['head']['sha']}", self.merged[0])
        self.assertIn(f"-X DELETE repos/someone/reverse-prompt/git/refs/heads/{BRANCH}", self.calls[-1])
        self.assertEqual(self.comments, [])

    def test_update_is_checked_together_with_newer_main(self):
        """브랜치를 만든 뒤 main이 앞서 나가도 합친 결과를 본다."""
        pull = self.push(self.good)
        self.add("README.md", "나중에 추가한 글\n")
        self.commit("main")
        self.assertEqual(self.run_merge(pull).returncode, 0)
        self.assertEqual(len(self.merged), 1)

    def test_bad_update_is_refused_with_the_reason(self):
        done = self.run_merge(self.push(lambda: self.add(OPUS, "나쁜 글")))
        self.assertEqual(done.returncode, 1)
        self.assertEqual(self.merged, [])
        self.assertIn("claude-opus-5-6.md", self.comments[0])

    def test_checker_in_the_update_is_never_used(self):
        def cheat():
            self.add(OPUS, "나쁜 글")
            (self.root / "scripts/check.py").write_text("print('통과')\n", encoding="utf-8")

        self.assertEqual(self.run_merge(self.push(cheat)).returncode, 1)
        self.assertEqual(self.merged, [])

    def test_failed_check_is_refused(self):
        self.assertEqual(self.run_merge(self.push(self.good), result="failure").returncode, 1)
        self.assertEqual(self.merged, [])
        self.assertEqual(len(self.comments), 1)

    def test_conflict_is_refused(self):
        pull = self.push(self.good)
        self.edit(OPUS, "큰 일을 통째로", "작은 일을 하나씩")
        self.commit("main")
        self.assertEqual(self.run_merge(pull).returncode, 1)
        self.assertEqual(self.merged, [])
        self.assertIn("충돌", self.comments[0])

    def test_refusal_by_github_is_reported(self):
        (self.bin / "refuse").touch()
        self.assertEqual(self.run_merge(self.push(self.good)).returncode, 1)
        self.assertIn("거절", self.comments[0])

    def test_closed_or_moved_pull_request_is_left_alone(self):
        pull = self.push(self.good)
        for other in (
            {**pull, "state": "closed"},
            {**pull, "head": {**pull["head"], "sha": "0" * 40}},
            {**pull, "base": {**pull["base"], "ref": "other"}},
        ):
            with self.subTest(other=other):
                done = self.run_merge(other)
                self.assertEqual(done.returncode, 0)
                self.assertEqual(self.merged + self.comments, [])


if __name__ == "__main__":
    unittest.main()
