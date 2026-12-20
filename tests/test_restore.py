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


class Command(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
