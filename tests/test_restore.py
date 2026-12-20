"""view --lossless と restore の往復の検査。

本文は架空のものだけ。実行：python3 -m unittest discover -s tests
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
TOOL = os.path.join(ROOT, "md-yaml.py")
RUBY = "/usr/bin/ruby"
sys.path.insert(0, os.path.join(ROOT, "src"))

from md_yaml.document import parse  # noqa: E402
from md_yaml.restore import restore  # noqa: E402
from md_yaml.viewer import lossless_yaml, show  # noqa: E402
from md_yaml.yamlread import read  # noqa: E402

# 改行は LF で書き、variants() で CRLF・BOM・末尾改行なしも作る
SAMPLES = {
    "plain": "---\ntitle: 会議\ntags: [a, b]\n---\n\n前置き\n\n# 題\n\n本文\n\n## 子\n\n子の文\n\n# 次\n次の文\n",
    "no_blank": "# a\n本文\n## b\n## c\n本文\n",
    "many_blank": "\n\n前置き\n\n\n\n# a\n\n\n\n本文\n\n\n\n## b\n\n\n\n",
    "spaces_only": "# a\n   \n本文  \n\t\n  \n## b\n    字下げ\n",
    "headings": "  ## 字下げの見出し\n#\t後ろがタブ\n##  空白が 2 つ  \n## 閉じ ##\n##\n### # 中の#\n###### 深い\n",
    "fence": "# a\n\n```\n# コード\n```\n\n~~~~\n## 閉じていない\n",
    "no_heading": "ただの文\n\n2 行目\n",
    "only_newline": "\n",
    "empty": "",
    "blank_lines_only": "\n\n\n",
    "heading_only": "# a\n",
    "fm_dots": "---\ntitle: a\n...\n# a\n",
    "fm_empty": "---\n---\n# a\n",
    "fm_blank": "---\n\n  \n---\n本文\n",
    "fm_only": "---\ntitle: a\n---\n",
    "fm_inner_blank": "---\ntitle: a\n\nnote: |\n  1 行目\n\n  2 行目\n---\n# a\n",
    "hr_first": "---\n閉じない区切り線\n\n# a\n",
    "setext": "題\n===\n\n小\n---\n",
    "special": "---\nt: \"x\u2028y\"\n---\n前\u00a0置き\n# 見出し\u00a0と\u3000空白 ##\n制御\x07文字 \u2029 行\r戻り\n## \ufeff印\n本文 \U0001F600 \\ \" '\n",
    "yaml_like": "# - id: \"h1@0001\"\nsections: []\n    body: |2+\n- x\n\n## body: |2-\nfront_matter: null\n# title: \"a\"\n",
    "mixed_newline": "---\r\ntitle: a\n---\n# a\r\n本文\n\r\n## b\r\n",
    "cr_at_end": "# a\n本文\r\r\n本文\r",
}


def variants(text):
    """LF・CRLF・BOM 付き・末尾改行なし（LF と CRLF）のバイト列を返す。"""
    crlf = text.replace("\n", "\r\n")
    cases = {
        "lf": text,
        "crlf": crlf,
        "bom": "\ufeff" + text,
        "nofinal": text[:-1] if text.endswith("\n") else text,
        "crlf_nofinal": crlf[:-2] if crlf.endswith("\r\n") else crlf,
    }
    return {k: v.encode("utf-8") for k, v in cases.items()}


def lossless(data, *refs):
    return lossless_yaml(parse("a.md", data), "a.md", refs)


def back(text):
    return restore(text.encode("utf-8"), "a.yaml").encode("utf-8")


def repo_md():
    p = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "-z", "*.md"],
                       cwd=ROOT, capture_output=True)
    names = p.stdout.decode("utf-8", "surrogateescape").split("\0")
    return [os.path.join(ROOT, n) for n in names if n and os.path.isfile(os.path.join(ROOT, n))]


def all_cases():
    for name, text in SAMPLES.items():
        for kind, data in variants(text).items():
            yield f"{name}/{kind}", data
    for path in repo_md():
        with open(path, "rb") as f:
            raw = f.read()
        yield path, raw
        for kind, data in variants(raw.decode("utf-8-sig").replace("\r\n", "\n")).items():
            yield f"{path}/{kind}", data


class RoundTrip(unittest.TestCase):
    def test_whole_document_is_byte_exact(self):
        for name, data in all_cases():
            with self.subTest(case=name):
                self.assertEqual(back(lossless(data)), data)

    def test_selected_sections_are_the_same_as_show(self):
        for name, data in all_cases():
            doc = parse("a.md", data)
            ids = [n.id for n in doc.nodes]
            picks = [[i] for i in ids]
            if len(ids) > 1:
                picks += [[ids[-1], ids[0]], ids[::-1]]
            for pick in picks:
                want = show(doc, *pick).encode("utf-8")
                if [n.title for n in parse("a.md", want).nodes] != [
                        n.title for i in pick for n in _subtree(doc, i)]:
                    continue  # 閉じていないコードの囲みが、後ろの節を飲み込む組み合わせ
                with self.subTest(case=name, pick=pick):
                    self.assertEqual(back(lossless(data, *pick)), want)

    def test_unchanged_output_keeps_the_normal_keys(self):
        data = SAMPLES["plain"].encode("utf-8")
        text = lossless(data)
        for key in ("file: ", "lossless: 1", "front_matter:", "preamble: |2+", "lines: ", "chars: "):
            self.assertIn(key, text)
        self.assertNotIn("heading:", text)  # 「# 名前」の形の見出し行は、原文を足さない
        self.assertIn('heading: "## 閉じ ##"', lossless(SAMPLES["headings"].encode("utf-8")))

    def test_crlf_document_stays_readable(self):
        """CRLF の文書でも、本文は \\r のない行で出る（直して使える形）。"""
        text = lossless(variants(SAMPLES["plain"])["crlf"])
        self.assertIn("newline: crlf", text)
        self.assertIn("body: |2+\n", text)
        self.assertNotIn("\\r", text)

    @unittest.skipUnless(os.path.exists(RUBY), "/usr/bin/ruby が無い")
    def test_ruby_reads_the_same_text(self):
        """ruby の YAML の読み込みと、自前の読み込みで、本文と見出しが同じになる。"""
        texts = [lossless(data) for _, data in all_cases()]
        script = (
            'require "yaml"; require "json"; require "date"; $stdin.set_encoding("UTF-8");'
            " w = ->(n){ (n||[]).map{|s| [s['title'], s['heading'], s['body'], w.(s['sections'])] } };"
            " out = JSON.parse($stdin.read).map{|t| d = YAML.load(t); [d['preamble'], w.(d['sections'])] };"
            " puts JSON.generate(out)"
        )
        r = subprocess.run([RUBY, "-e", script], input=json.dumps(texts).encode("utf-8"), capture_output=True)
        self.assertEqual(r.returncode, 0, r.stderr.decode("utf-8", "replace")[:500])

        def walk(nodes):
            return [[s["title"], s.get("heading"), s.get("body"), walk(s.get("sections", []))] for s in nodes]

        for text, got in zip(texts, json.loads(r.stdout.decode("utf-8"))):
            mine = read(text, "a.yaml")
            self.assertEqual(got, [mine.get("preamble"), walk(mine["sections"])], text)


def _subtree(doc, nid):
    node = next(n for n in doc.nodes if n.id == nid)
    return [n for n in doc.nodes if node.start <= n.start < node.end]


class Tool(unittest.TestCase):
    """一時フォルダと、コマンドの実行。"""

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)

    def path(self, name, data=None):
        path = os.path.join(self.dir, name)
        if data is not None:
            with open(path, "wb") as f:
                f.write(data)
        return path

    def run_tool(self, *args, stdin=b""):
        p = subprocess.run([sys.executable, TOOL, *args], input=stdin, capture_output=True)
        return p.returncode, p.stdout, p.stderr.decode("utf-8")


class Command(Tool):
    def test_same_steps_as_a_user(self):
        data = variants(SAMPLES["plain"])["crlf"]
        a = self.path("a.md", data)
        y, b = self.path("a.yaml"), self.path("b.md")
        self.assertEqual(self.run_tool("view", a, "--lossless", "-o", y), (0, b"", ""))
        self.assertEqual(self.run_tool("restore", y, "-o", b), (0, b"", ""))
        with open(b, "rb") as f:
            self.assertEqual(f.read(), data)
        with open(y, "rb") as f:
            self.assertEqual(self.run_tool("restore", "-", stdin=f.read()), (0, data, ""))

    def test_fix_levels_cannot_be_combined(self):
        a = self.path("a.md", b"# a\n### b\n")
        code, out, err = self.run_tool("view", a, "--lossless", "--fix-levels")
        self.assertEqual((code, out), (2, b""))
        self.assertIn("--fix-levels", err)

    def test_normal_view_output_is_refused(self):
        a = self.path("a.md", b"# a\n\nx\n")
        normal = self.run_tool("view", a)[1]
        out = self.path("b.md", b"keep\n")
        code, stdout, err = self.run_tool("restore", self.path("a.yaml", normal), "-o", out, "-y")
        self.assertEqual((code, stdout), (1, b""))
        self.assertIn("--lossless", err)
        with open(out, "rb") as f:
            self.assertEqual(f.read(), b"keep\n")

    def test_output_cannot_be_the_input(self):
        y = self.path("a.yaml", lossless(b"# a\n").encode("utf-8"))
        self.assertEqual(self.run_tool("restore", y, "-o", y, "-y")[0], 2)


# 直す前の文書。下の 4 つの直し方で、戻した結果を手で書いた Markdown と比べる
BEFORE = "---\ntitle: a\n---\n# 題\n\n## 概要\n\n目的の文\n\n## 手順 ##\n\n手順の文\n"


class Edited(unittest.TestCase):
    """view --lossless の YAML を直して戻す。"""

    def setUp(self):
        self.text = lossless(BEFORE.encode("utf-8"))

    def edit(self, old, new):
        self.assertEqual(self.text.count(old), 1, old)
        self.text = self.text.replace(old, new)

    def result(self):
        return back(self.text).decode("utf-8")

    def block(self, title):
        """title の節の、YAML の上での始まりから次の節の手前まで。"""
        start = self.text.rindex("      - id:", 0, self.text.index(f'title: "{title}"'))
        end = self.text.find("      - id:", start + 1)
        return self.text[start:end if end >= 0 else len(self.text)]

    def test_edited_body(self):
        self.edit("          目的の文\n", "          直した文\n          2 行目\n")
        self.assertEqual(self.result(), BEFORE.replace("目的の文\n", "直した文\n2 行目\n"))

    def test_removed_section(self):
        self.edit(self.block("概要"), "")
        self.assertEqual(self.result(), "---\ntitle: a\n---\n# 題\n\n## 手順 ##\n\n手順の文\n")

    def test_added_section(self):
        self.text += '      - level: 2\n        title: "追加"\n        body: |2+\n\n          足した文\n'
        self.assertEqual(self.result(), BEFORE + "## 追加\n\n足した文\n")

    def test_rebuilt_heading_is_reported(self):
        """heading の行を使わないときは、黙らずに知らせる。"""
        self.edit('heading: "## 手順 ##"', 'heading: "## 目的 ##"')
        notes = []
        out = restore(self.text.encode("utf-8"), "a.yaml", notes)
        self.assertIn("\n## 手順\n", out)
        self.assertEqual(len(notes), 1, notes)
        self.assertIn("## 目的 ##", notes[0])

    def test_renamed_title_and_level(self):
        self.edit('title: "手順"', 'title: "進め方"')  # 原文の見出し行（## 手順 ##）は使わなくなる
        self.edit('level: 2\n        title: "概要"', 'level: 3\n        title: "まとめ"')
        self.assertEqual(self.result(), BEFORE.replace("## 手順 ##", "## 進め方").replace("## 概要", "### まとめ"))


class Notes(Tool):
    def test_partial_yaml_is_reported_before_writing(self):
        """節だけの YAML は、全体ではないことを知らせる。"""
        a = self.path("a.md", BEFORE.encode("utf-8"))
        y = self.path("a.yaml")
        self.run_tool("view", a, "概要", "--lossless", "-o", y)
        code, out, err = self.run_tool("restore", y)
        self.assertEqual((code, out), (0, "## 概要\n\n目的の文\n\n".encode("utf-8")))
        self.assertIn("選んだ節だけ", err)

    def test_deep_nesting_is_refused_without_a_traceback(self):
        lines = ["file: \"a.md\"", "lossless: 1", "front_matter: null", "sections:"]
        for k in range(400):
            pad = " " * (2 + 4 * k)
            lines += [f"{pad}- level: 1", f'{pad}  title: "x"', f"{pad}  sections:"]
        code, out, err = self.run_tool("restore", "-", stdin=("\n".join(lines) + "\n").encode("utf-8"))
        self.assertEqual((code, out), (1, b""))
        self.assertNotIn("Traceback", err)
        self.assertIn("入れ子が深すぎる", err)


class Refused(Tool):
    """読めない YAML や、構成が合わない直し方は、理由を出して何も書かない。"""

    def cases(self):
        y = lossless(BEFORE.encode("utf-8"))
        swaps = {
            "引用符のない名前": ('title: "概要"', "title: 概要", "値の形が違う"),
            "知らない項目": ('title: "概要"', 'title: "概要"\n        summary: "x"', "知らない項目: summary"),
            "塊の指定を変えた": ("body: |2+\n\n          目的の文", "body: |2-\n\n          目的の文", "値の形が違う"),
            "字下げが足りない": ("          目的の文", "      目的の文", "読めない YAML"),
            "同じ項目が 2 回": ('title: "概要"', 'title: "概要"\n        title: "b"', "同じ項目が 2 回"),
            "深さが範囲外": ('level: 2\n        title: "概要"', 'level: 7\n        title: "概要"', "level"),
            "本文に見出し": ("          目的の文", "          ## 書き足し", "見出しが YAML と合わない"),
            "閉じない囲み": ("          目的の文", "          ```", "見出しが YAML と合わない"),
            "入れ子と深さが違う": ('level: 2\n        title: "概要"', 'level: 1\n        title: "概要"', "見出しが YAML と合わない"),
            "front がない": ("front_matter:\n  title: a\n", "", "front_matter がない"),
            "区切りが数": ("front_matter:\n", "front_matter_open: 3\nfront_matter:\n", "front_matter_open"),
            "真偽が文字列": ("lossless: 1\n", 'lossless: 1\nbom: "true"\n', "bom"),
            "対でない代用符号": ('title: "概要"', 'title: "\\ud800"', "UTF-8 で書けない"),
            "全体に partial を足した": ("lossless: 1\n", "lossless: 1\npartial: true\n", "partial"),
            "見出し行に改行": ('heading: "## 手順 ##"', 'heading: "## 手順 ##\\n"', "heading"),
            "間の空行": ("lossless: 1\n", "lossless: 1\n\n", "空行は置けない"),
        }
        for name, (old, new, reason) in swaps.items():
            self.assertEqual(y.count(old), 1, name)
            yield name, y.replace(old, new), reason

    def test_target_is_not_touched(self):
        out = self.path("b.md", b"keep\n")
        for name, text, reason in self.cases():
            with self.subTest(name=name):
                code, stdout, err = self.run_tool("restore", self.path("a.yaml", text.encode("utf-8")), "-o", out, "-y")
                self.assertEqual((code, stdout), (1, b""), err)
                self.assertIn(reason, err)
                self.assertNotIn("Traceback", err)
                with open(out, "rb") as f:
                    self.assertEqual(f.read(), b"keep\n")


if __name__ == "__main__":
    unittest.main()
