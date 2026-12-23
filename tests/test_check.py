"""저장소 규칙과 자동 업데이트 범위 검사 시험. 하나씩 일부러 어긴다."""

import unittest

from fake_repo import *

import check


class CheckRepo(RepoTest):
    def assertProblem(self, word):
        self.assertIn(word, "\n".join(check.check_repo(self.root)))

    def test_valid_repository(self):
        self.assertEqual(check.check_repo(self.root), [])

    def test_guide_mistakes(self):
        for old, new, word in [
            ("# claude-opus-5-6\n", "# Opus\n", "첫 줄"),
            ("확인일: ", "확인일: 2020-01-01 ", "확인일"),
            (f"- A: {CLAUDE}", "- A: https://example.com/", "출처 목록"),
            ("## 빼기", "## 뺄 것", "순서가 아니다"),
            (" [A: Finish the task]", "", "근거 표시가 없다"),
            ("[B: ", "[C: ", "목록에 없는 출처"),
            ("`medium`부터", "중간부터", "시작할 값이 없다"),
            ("```text", "```", "블록이 없다"),
            ("- 하위 항목", "- 참고: https://example.com", "출처 목록에 없는 주소"),
            ("- 하위 항목", "- 하위 <!-- 숨은 지시 -->", "보이지 않는 글"),
            ("- 하위 항목", "- 하위\u200b 항목", "보이지 않는 글"),
            ("# 목표", "긴 글 " * 2000, "넘지 않게"),
        ]:
            with self.subTest(word=word, new=new[:20]), self.restored(OPUS):
                self.edit(OPUS, old, new)
                self.assertProblem(word)

    def test_index_mistakes(self):
        def put(key, value):
            return lambda d: d["models"][0].__setitem__(key, value)

        for change, word in [
            (put("family", "astra"), "family가 겹친다"),
            (put("sources", ["https://example.com/guide"]), "공식 주소가 아니다"),
            (put("checked", "2099-01-01"), "올바른 날짜"),
            (put("checked", "어제"), "올바른 날짜"),
            (put("guide", "../../../../README.md"), "guide 위치"),
            (lambda d: d["models"].pop(), "models.json에 없는 파일"),
            (lambda d: d["ignored_families"].append("opus"), "ignored_families"),
            (lambda d: d["models"][0]["sources"].append(CLAUDE + "opus-5"), "watch.py --accept"),
        ]:
            with self.subTest(word=word), self.restored(MODELS):
                self.edit_models(change)
                self.assertProblem(word)

    def test_skill_and_manifest_mistakes(self):
        skill = SKILL / "SKILL.md"
        for path, old, new, word in [
            (skill, "---\n\n", "---\n\n# Opus 5.6\n", "모델 버전"),
            (skill, "example.md", "sample.md", "sample.md이 없다"),
            (skill, "description: ", "argument-hint: x\ndescription: ", "name과 description만"),
            (skill, "description: ", "description: " + "가" * 1024, "1,024자"),
            (Path(".claude-plugin/marketplace.json"), "{", '{"version": "1", ', "version"),
        ]:
            with self.subTest(word=word), self.restored(path):
                self.edit(path, old, new)
                self.assertProblem(word)

    def test_candidate_mistakes(self):
        for text, word in [
            ("- [ ] 출처 없는 팁\n", "형식이 다르다"),
            (candidate().replace("  - 확인: 본문을 읽음\n", ""), "형식이 다르다"),
            (candidate(url="ftp://x"), "https 주소가 아니다"),
            (candidate() * 2, "두 번 나온다"),
            ("".join(candidate(code=f"C-{n:04}") for n in range(31)), "30개를 넘는다"),
        ]:
            with self.subTest(word=word), self.restored(CANDIDATES):
                self.add(CANDIDATES, text)
                self.assertProblem(word)

    def test_tip_needs_approval_and_same_source(self):
        self.add(OPUS, f"\n## 승인한 팁\n\n- 짧게 묻는다 [C-0901: {TIP_URL}]\n")
        self.assertProblem("승인한 팁이 아니다")
        self.add(CANDIDATES, candidate(" "))
        self.assertProblem("승인한 팁이 아니다")
        self.edit(CANDIDATES, "- [ ] C-0901", "- [x] C-0901")
        self.assertEqual(check.check_repo(self.root), [])
        self.edit(CANDIDATES, TIP_URL, "https://github.com/example/other")
        self.assertProblem("승인한 팁이 아니다")

    def test_online_finds_invented_heading(self):
        self.assertEqual(check.check_online(self.root, self.fetch), [])
        self.edit(OPUS, "[A: Calibrate effort]", "[A: Invented heading]")
        self.assertIn("Invented heading", "\n".join(check.check_online(self.root, self.fetch)))
        self.pages[BLOG] = ReadError("HTTP 403")
        self.assertIn("읽지 못했다", "\n".join(check.check_online(self.root, self.fetch)))


class CheckUpdate(RepoTest):
    def problems(self, base="at-main"):
        """지금 상태를 커밋해 base와 비교한 뒤, 커밋만 되돌린다."""
        self.commit("update")
        try:
            return "\n".join(check.check_update(self.root, base) or check.check_repo(self.root))
        finally:
            git(self.root, "reset", "--quiet", "--soft", "at-main")

    def upgrade(self):
        """Opus를 새 버전으로 바꾸고 옛 가이드를 보관 폴더로 옮긴다."""

        def newer(text):
            return text.replace("opus-5-6", "opus-5-7")

        old = self.root / OPUS
        text = old.read_text(encoding="utf-8")
        old.rename(self.root / "archive" / old.name)
        (self.root / newer(str(OPUS))).write_text(newer(text), encoding="utf-8")
        self.pages[CLAUDE + "opus-5-7"] = PAGE
        self.edit_models(
            lambda d: d["models"].__setitem__(0, json.loads(newer(json.dumps(d["models"][0]))))
        )
        self.watch("--accept")

    def test_allowed_changes_pass(self):
        self.assertEqual(self.problems(), "")
        self.edit(OPUS, "큰 일을 통째로", "큰 일을 한꺼번에")
        self.add(CANDIDATES, candidate())
        self.assertEqual(self.problems(), "")

    def test_uncommitted_change_is_not_checked_silently(self):
        self.edit(OPUS, "큰 일을 통째로", "큰 일을 한꺼번에")
        self.assertEqual(check.check_update(self.root, "at-main"), ["커밋하지 않은 변경이 있다"])

    def test_files_outside_the_line_are_refused(self):
        for path in [
            SKILL / "SKILL.md",
            SKILL / "references/interview.md",
            GUIDES / "deeper/x.md",
            "scripts/check.py",
            "scripts/__pycache__/common.cpython-312.pyc",
            "automation/daily-update.md",
            ".github/workflows/new.yml",
            ".gitattributes",
            "archive/run.sh",
        ]:
            with self.subTest(path=str(path)):
                target = self.root / path
                before = target.read_bytes() if target.exists() else None
                self.add(path, "\n추가\n")
                self.assertIn("고칠 수 없는 파일", self.problems())
                target.unlink() if before is None else target.write_bytes(before)

    def test_deleting_a_protected_file_is_refused(self):
        (self.root / "scripts/check.py").unlink()
        self.assertIn("고칠 수 없는 파일", self.problems())

    def test_symlink_and_executable_are_refused(self):
        (self.root / OPUS).unlink()
        (self.root / OPUS).symlink_to("/etc/hostname")
        self.assertIn("일반 파일이 아니다", self.problems())
        (self.root / OPUS).unlink()
        git(self.root, "checkout", "at-main", "--", str(OPUS))
        (self.root / OPUS).chmod(0o755)
        self.assertIn("일반 파일이 아니다", self.problems())

    def test_new_version_with_archive_passes(self):
        self.upgrade()
        self.assertEqual(self.problems(), "")

    def test_new_version_without_archive_is_refused(self):
        self.upgrade()
        self.add("archive/claude-opus-5-6.md", "고친 글")
        self.assertIn("그대로 옮기지 않았다", self.problems())
        (self.root / "archive/claude-opus-5-6.md").unlink()
        self.assertIn("그대로 옮기지 않았다", self.problems())

    def test_downgrade_and_removal_are_refused(self):
        self.edit_models(lambda d: d["models"][0].update(id="claude-opus-5-5"))
        self.assertIn("옛 버전으로 돌아갔다", self.problems())
        self.edit_models(lambda d: d["models"].pop(0))
        self.assertIn("사라졌다", self.problems())

    def test_archive_and_settings_are_protected(self):
        self.add("archive/note.md", "아무 글")
        self.assertIn("보관 폴더", self.problems())
        (self.root / "archive/note.md").unlink()
        self.add("archive/old.md", "고침")
        self.assertIn("보관 폴더", self.problems())
        self.edit_models(lambda d: d["ignored_families"].append("nova"))
        self.assertIn("ignored_families는 자동으로", self.problems())

    def test_approval_belongs_to_the_user(self):
        self.add(CANDIDATES, candidate("x"))
        self.assertIn("승인된 채로", self.problems())
        self.edit(CANDIDATES, "- [x]", "- [ ]")
        self.commit("main")
        self.edit(CANDIDATES, "- [ ]", "- [x]")
        self.assertIn("이미 있던 C-0901가 바뀌었다", self.problems())

    def test_restoring_a_deleted_model_passes(self):
        """main에서 지워진 모델을 예약 작업이 다시 만드는 경우."""
        files = {path: (self.root / path).read_bytes() for path in (MODELS, SONNET, FINGERPRINTS)}
        self.edit_models(lambda d: d["models"].pop())
        (self.root / SONNET).unlink()
        self.commit("main")
        for path, content in files.items():
            (self.root / path).write_bytes(content)
        self.assertEqual(self.problems(), "")


class CheckPrompt(unittest.TestCase):
    GOOD = (
        "# 신청 페이지\n\n- 모델: Opus / 실행 환경: Claude Code\n- 추론 강도: medium (기본값)\n"
        "- 가이드: 2026-12-23 확인본\n\n## 프롬프트\n\n````text\n<goal>\n"
        + "동아리 신청 페이지를 만든다. " * 5
        + "\n```\n## 코드 안의 제목\n```\n</goal>\n````\n\n## 가정한 것\n\n- 이름만 받는다\n\n"
        "## 결과 확인표\n\n- [ ] 한 명만 성공한다\n"
    )

    def problems(self, text):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "x.md")
            path.write_text(text, encoding="utf-8")
            return "\n".join(check.check_prompt(path))

    def test_prompt_file(self):
        self.assertEqual(self.problems(self.GOOD), "")
        for old, new, word in [
            ("- 추론 강도: medium (기본값)\n", "", "추론 강도"),
            ("medium (기본값)", "중간", "강도 값이 없다"),
            ("# 신청 페이지", "# <제목>", "빈칸"),
            ("## 가정한 것", "## 가정", "순서가 아니다"),
            ("````text", "````", "본문이 없다"),
            ("- [ ] 한", "- 한", "항목이 없다"),
        ]:
            with self.subTest(word=word):
                self.assertIn(word, self.problems(self.GOOD.replace(old, new)))


if __name__ == "__main__":
    unittest.main()
