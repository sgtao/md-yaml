"""md-yaml の検査（架空の見本だけを使う）。

期待値は手で書いたもの。md-yaml の出力から作らない。
実行：python3 -m unittest discover -s tests
"""
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "..", "md-yaml.py")
FIX = os.path.join(HERE, "fixtures")


def run(*args):
    p = subprocess.run([sys.executable, TOOL, *args], cwd=FIX, capture_output=True)
    return p.returncode, p.stdout, p.stderr.decode("utf-8")


# memo.md の「## 決定事項」の節（行 4〜13）。手で書いた期待値。
DECISIONS = (
    "## 決定事項\n"
    "- 日程を決めた\n"
    "\n"
    "```text\n"
    "# これはコードの中\n"
    "```\n"
    "\n"
    "### 詳細\n"
    "細部\n"
    "\n"
)


class Toc(unittest.TestCase):
    def test_memo_toc_has_ids_depth_and_line(self):
        code, out, _ = run("toc", "memo.md")
        self.assertEqual(code, 0)
        self.assertEqual(out.decode("utf-8"),
                         "h1@0001 会議メモ (L1)\n"
                         "  h2@0002 決定事項 (L4)\n"
                         "    h3@0003 詳細 (L11)\n"
                         "  h2@0004 次回 (L14)\n")

    def test_closing_hash_is_not_part_of_name_and_tag_is_not_heading(self):
        code, out, _ = run("toc", "prompts.md")
        self.assertEqual(code, 0)
        self.assertEqual(out.decode("utf-8"),
                         "h2@0001 活用例 (L1)\n"
                         "h2@0002 注意 (L3)\n"
                         "h2@0003 注意 (L5)\n")


class Show(unittest.TestCase):
    def test_show_by_name(self):
        code, out, _ = run("show", "memo.md", "次回")
        self.assertEqual(code, 0)
        self.assertEqual(out, "## 次回\n次回の議題\n".encode("utf-8"))

    def test_section_includes_children_and_code_fence_hash_is_not_heading(self):
        code, out, _ = run("show", "memo.md", "決定事項")
        self.assertEqual(code, 0)
        self.assertEqual(out, DECISIONS.encode("utf-8"))

    def test_until_then_id_in_given_order(self):
        code, out, _ = run("show", "memo.md", "--until", "次回", "h3@0003")
        self.assertEqual(code, 0)
        expected = ("# 会議メモ\n開始は 10 時。\n\n" + DECISIONS
                    + "### 詳細\n細部\n\n")
        self.assertEqual(out, expected.encode("utf-8"))

    def test_closing_hash_heading_found_by_id(self):
        code, out, _ = run("show", "prompts.md", "h2@0002")
        self.assertEqual(code, 0)
        self.assertEqual(out, "## 注意 ##\n最後の行\n".encode("utf-8"))

    def test_duplicate_name_fails_and_lists_ids(self):
        code, _, err = run("show", "prompts.md", "注意")
        self.assertEqual(code, 1)
        self.assertIn("同じ名前の節が 2 件", err)
        self.assertIn("h2@0002", err)
        self.assertIn("h2@0003", err)

    def test_missing_name_fails(self):
        code, _, err = run("show", "memo.md", "存在しない")
        self.assertEqual(code, 1)
        self.assertIn("見つからない", err)

    def test_id_with_wrong_depth_is_missing(self):
        # 4 番目の見出しは「次回」（深さ 2）。深さ 3 と書いたら、ない節として扱う。
        code, _, err = run("show", "memo.md", "h3@0004")
        self.assertEqual(code, 1)
        self.assertIn("見つからない", err)

    def test_no_names_and_no_until_is_usage_error(self):
        code, _, _ = run("show", "memo.md")
        self.assertEqual(code, 2)


class View(unittest.TestCase):
    def test_full_view_of_memo(self):
        code, out, _ = run("view", "memo.md")
        self.assertEqual(code, 0)
        expected = (
            'file: "memo.md"\n'
            "front_matter: null\n"
            "sections:\n"
            '  - id: "h1@0001"\n'
            "    level: 1\n"
            '    title: "会議メモ"\n'
            "    line: 1\n"
            "    lines: 2\n"
            "    chars: 9\n"
            "    body: |2-\n"
            "      開始は 10 時。\n"
            "    sections:\n"
            '      - id: "h2@0002"\n'
            "        level: 2\n"
            '        title: "決定事項"\n'
            "        line: 4\n"
            "        lines: 6\n"
            "        chars: 28\n"
            "        body: |2-\n"
            "          - 日程を決めた\n"
            "\n"
            "          ```text\n"
            "          # これはコードの中\n"
            "          ```\n"
            "        sections:\n"
            '          - id: "h3@0003"\n'
            "            level: 3\n"
            '            title: "詳細"\n'
            "            line: 11\n"
            "            lines: 2\n"
            "            chars: 2\n"
            "            body: |2-\n"
            "              細部\n"
            '      - id: "h2@0004"\n'
            "        level: 2\n"
            '        title: "次回"\n'
            "        line: 14\n"
            "        lines: 1\n"
            "        chars: 5\n"
            "        body: |2-\n"
            "          次回の議題\n"
        )
        self.assertEqual(out.decode("utf-8"), expected)

    def test_view_by_id_gives_only_that_section(self):
        code, out, _ = run("view", "memo.md", "h2@0002")
        self.assertEqual(code, 0)
        expected = (
            'file: "memo.md"\n'
            "sections:\n"
            '  - id: "h2@0002"\n'
            "    level: 2\n"
            '    title: "決定事項"\n'
            "    line: 4\n"
            "    lines: 6\n"
            "    chars: 28\n"
            "    body: |2-\n"
            "      - 日程を決めた\n"
            "\n"
            "      ```text\n"
            "      # これはコードの中\n"
            "      ```\n"
            "    sections:\n"
            '      - id: "h3@0003"\n'
            "        level: 3\n"
            '        title: "詳細"\n'
            "        line: 11\n"
            "        lines: 2\n"
            "        chars: 2\n"
            "        body: |2-\n"
            "          細部\n"
        )
        self.assertEqual(out.decode("utf-8"), expected)

    def test_front_matter_is_shown_as_is(self):
        code, out, _ = run("view", "index.md")
        self.assertEqual(code, 0)
        expected = (
            'file: "index.md"\n'
            "front_matter:\n"
            "  title: 架空の索引\n"
            "sections:\n"
            '  - id: "h1@0001"\n'
            "    level: 1\n"
            '    title: "架空の索引"\n'
            "    line: 4\n"
            "    lines: 2\n"
            "    chars: 5\n"
            "    body: |2-\n"
            "      説明です。\n"
            "    sections:\n"
            '      - id: "h2@0002"\n'
            "        level: 2\n"
            '        title: "一覧"\n'
            "        line: 7\n"
            "        lines: 2\n"
            "        chars: 6\n"
            "        body: |2-\n"
            "          - 項目 A\n"
            '      - id: "h2@0003"\n'
            "        level: 2\n"
            '        title: "末尾"\n'
            "        line: 10\n"
            "        lines: 1\n"
            "        chars: 3\n"
            "        body: |2-\n"
            "          終わり\n"
        )
        self.assertEqual(out.decode("utf-8"), expected)


class Pipeline(unittest.TestCase):
    """架空の見本 3 件を、作業例と同じ形で結合する（区切りの行を挟む）。"""

    def test_three_inputs_join_is_byte_exact(self):
        parts = []
        for args in (
            ("show", "index.md", "--until", "一覧"),
            ("show", "memo.md", "決定事項"),
        ):
            code, out, _ = run(*args)
            self.assertEqual(code, 0)
            parts.append(out)
        parts.append(b"\n---\n")
        code, out, _ = run("show", "prompts.md", "h2@0001")
        self.assertEqual(code, 0)
        parts.append(out)
        expected = (
            "---\ntitle: 架空の索引\n---\n# 架空の索引\n説明です。\n\n"
            + DECISIONS
            + "\n---\n"
            + "## 活用例\n例 1\n"
        )
        self.assertEqual(b"".join(parts), expected.encode("utf-8"))


if __name__ == "__main__":
    unittest.main()
