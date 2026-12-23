"""공식 문서 감시 시험."""

import unittest
import urllib.error
from email.message import Message
from unittest import mock

from fake_repo import *

import check


class Watch(RepoTest):
    def make_old(self):
        for path in (MODELS, *(SKILL / m["guide"] for m in self.models()["models"])):
            self.edit(path, str(common.today()), "2026-12-01")
        self.edit_models(lambda d: [m.update(checked="2026-12-01") for m in d["models"]])

    def test_nothing_changed(self):
        self.assertEqual(self.watch(), 0)
        self.assertIn("변경 없음", self.output)

    def test_whitespace_is_not_a_change(self):
        self.pages[BLOG] = PAGE.replace("설명\n", "설명  \n\n")
        self.assertEqual(self.watch(), 0)

    def test_changed_section_points_to_guide_lines(self):
        self.pages[CLAUDE + "opus-5-6"] = PAGE.replace("강도 설명", "새 권장") + "## Brand new\n글\n"
        self.assertEqual(self.watch(), 10)
        self.assertRegex(self.output, r"바뀜: Calibrate effort ← claude-opus-5-6\.md \d+줄")
        self.assertIn("새로 생김: Brand new", self.output)

    def test_unreadable_page_is_not_reported_as_unchanged(self):
        self.pages[BLOG] = ReadError("HTTP 403")
        self.assertEqual(self.watch(), 20)
        self.assertIn("변경이 없다는 뜻이 아니다", self.output)

    def test_missing_source_page_is_a_read_failure(self):
        del self.pages[BLOG]
        self.assertEqual(self.watch(), 20)

    def test_change_and_failure_together(self):
        self.pages[BLOG] = ReadError("HTTP 403")
        self.pages[CLAUDE + "sonnet-5-6"] += "## Brand new\n글\n"
        self.assertEqual(self.watch(), 30)

    def test_replaced_page_is_a_read_failure(self):
        self.pages[BLOG] = "## Page not found\n"
        self.assertEqual(self.watch(), 20)

    def test_list_without_model_names_is_a_read_failure(self):
        self.pages[OPENAI_LIST] = "새 디자인으로 바뀐 페이지"
        self.assertEqual(self.watch(), 20)

    def test_new_version_with_guide(self):
        self.pages[CLAUDE_LIST] += " claude-opus-5-7-20270115"
        self.pages[CLAUDE + "opus-5-7"] = PAGE
        self.assertEqual(self.watch(), 10)
        self.assertIn(f"- claude-opus-5-7: {CLAUDE}opus-5-7", self.output)

    def test_guide_shared_by_same_version(self):
        self.pages[OPENAI_LIST] += "(/models/gpt-6.4-sol.md) (/models/gpt-6.4-astra.md)"
        shared = OPENAI + "guides/latest-model/gpt-6.4-astra"
        self.pages[shared] = PAGE
        self.assertEqual(self.watch(), 10)
        self.assertIn(f"- gpt-6.4-sol: {shared}", self.output)

    def test_model_without_guide_is_reported_once(self):
        self.pages[CLAUDE_LIST] += " claude-opus-6"
        self.assertEqual(self.watch(), 10)
        self.assertIn("가이드가 아직 없음", self.output)
        self.assertEqual(self.watch("--accept"), 0)
        self.assertEqual(self.watch(), 0)
        self.assertIn("가이드를 기다리는 모델", self.output)
        self.pages[CLAUDE + "opus-6"] = PAGE
        self.assertEqual(self.watch(), 10)

    def test_unknown_error_on_new_guide_is_a_failure(self):
        self.pages[CLAUDE_LIST] += " claude-opus-6"
        self.pages[CLAUDE + "opus-6"] = ReadError("HTTP 503")
        self.assertIn(self.watch(), (20, 30))

    def test_new_family_and_nameless_model(self):
        self.pages[OPENAI_LIST] += "(/models/gpt-7.md) (/models/gpt-7-nova.md)"
        self.assertEqual(self.watch(), 10)
        self.assertIn("- gpt-7\n", self.output)
        self.assertIn("- gpt-7-nova\n", self.output)

    def test_deleted_model_is_found_again(self):
        self.edit_models(lambda d: d["models"].pop())
        (self.root / SONNET).unlink()
        self.assertEqual(self.watch(), 10)
        self.assertIn(f"- claude-sonnet-5-6: {CLAUDE}sonnet-5-6", self.output)
        self.assertEqual(self.watch("--accept"), 1)
        self.assertIn("저장하지 않았다", self.output)

    def test_deleted_guide_file_is_found(self):
        (self.root / OPUS).unlink()
        self.assertEqual(self.watch(), 10)
        self.assertIn("가이드 파일이 없음", self.output)

    def test_old_date_is_refreshed(self):
        self.make_old()
        self.assertEqual(self.watch(), 5)
        self.assertEqual(self.watch("--accept"), 0)
        self.assertEqual({m["checked"] for m in self.models()["models"]}, {str(common.today())})
        self.assertEqual(check.check_repo(self.root), [])
        self.assertEqual(self.watch(), 0)

    def test_date_stays_when_a_page_was_unreadable(self):
        self.make_old()
        self.pages[OPENAI + "guides/persistent"] = ReadError("HTTP 403")
        self.assertEqual(self.watch("--accept"), 20)
        old = [m["id"] for m in self.models()["models"] if m["checked"] == "2026-12-01"]
        self.assertEqual(old, ["gpt-6.3-astra"])
        self.assertEqual(check.check_repo(self.root), [])

    def test_accept_keeps_files_valid(self):
        self.pages[BLOG] += "## Brand new\n글\n"
        self.assertEqual(self.watch("--accept"), 0)
        self.assertEqual(check.check_repo(self.root), [])
        self.assertEqual(self.watch(), 0)

    def test_approved_tip_waits_for_work(self):
        self.add(CANDIDATES, candidate("x"))
        self.assertEqual(self.watch(), 10)
        self.assertIn("C-0901", self.output)
        self.add(OPUS, f"\n## 승인한 팁\n\n- 짧게 묻는다 [C-0901: {TIP_URL}]\n")
        self.assertEqual(self.watch(), 0)

    def test_tip_for_retired_model_is_ignored(self):
        self.add(CANDIDATES, candidate("x", model="claude-opus-5-5"))
        self.assertEqual(self.watch(), 0)


class ReadingPages(unittest.TestCase):
    def test_headings_inside_code_are_ignored(self):
        text = "---\na: 1\n---\n처음\n## 하나\n````md\n```\n## 코드\n```\n````\n### [둘](x) `셋`\n끝\n## 하나\n또\n"
        parts = common.split_sections(text)
        self.assertEqual(list(parts), ["머리말", "하나", "둘 셋", "하나 (2)"])
        self.assertIn("## 코드", parts["하나"])
        self.assertNotIn("a: 1", parts["머리말"])

    def fetch(self, body=b"## x", kind="text/markdown", url=BLOG + ".md", error=None):
        headers = Message()
        headers["Content-Type"] = kind
        response = mock.MagicMock()
        response.__enter__.return_value = mock.Mock(
            geturl=lambda: url, headers=headers, read=lambda size: body
        )
        patch = mock.patch("urllib.request.urlopen", side_effect=error, return_value=response)
        with patch as opened, mock.patch("time.sleep"):
            try:
                return common.fetch(BLOG), opened.call_count
            except ReadError as problem:
                return problem, opened.call_count

    def test_fetch(self):
        self.assertEqual(self.fetch(), ("## x", 1))
        self.assertIn("본문이 아니다", str(self.fetch(kind="text/html")[0]))
        self.assertIn("본문이 아니다", str(self.fetch(body=b" \n")[0]))
        self.assertIn("공식 주소가 아닌", str(self.fetch(url="https://example.com/x.md")[0]))

    def test_fetch_errors(self):
        for error, missing, tries in [
            (urllib.error.HTTPError("x", 404, "", None, None), True, 1),
            (urllib.error.HTTPError("x", 503, "", None, None), False, 3),
            (TimeoutError("느림"), False, 3),
        ]:
            with self.subTest(error=error):
                problem, count = self.fetch(error=error)
                self.assertEqual((problem.missing, count), (missing, tries))


if __name__ == "__main__":
    unittest.main()
