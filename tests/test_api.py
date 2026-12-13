"""公開 API（load・toc・show・set_front・MdYamlError）と、パッケージの決まりの検査。

本文は架空のものだけ。実行：python3 -m unittest discover -s tests
"""
import ast
import glob
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
SRC = os.path.join(ROOT, "src")
TOOL = os.path.join(ROOT, "md-yaml.py")
sys.path.insert(0, SRC)

import md_yaml  # noqa: E402
from md_yaml import MdYamlError, load, set_front, show, toc  # noqa: E402

DOC = "---\ntitle: 見本\n---\n# 章\n\n本文\n\n## 節\n\n中身\n\n# 次\n\n終わり\n"


def run(args, cwd, stdin=None):
    env = dict(os.environ, PYTHONPATH=SRC)
    return subprocess.run([sys.executable, *args], cwd=cwd, input=stdin, capture_output=True, env=env)


class TempDir(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.dir)

    def write(self, name, data):
        path = os.path.join(self.dir, name)
        with open(path, "wb") as f:
            f.write(data if isinstance(data, bytes) else data.encode("utf-8"))
        return path


class Api(TempDir):
    def test_public_names(self):
        self.assertEqual(sorted(md_yaml.__all__), ["MdYamlError", "load", "set_front", "show", "toc"])

    def test_toc_returns_lines(self):
        doc = load(self.write("a.md", DOC))
        self.assertEqual(toc(doc), ["h1@0001 章 (L4)", "  h2@0002 節 (L8)", "h1@0003 次 (L12)"])

    def test_show_matches_command(self):
        path = self.write("a.md", DOC)
        for names, until in ([("節",), None], [("h1@0003", "節"), None], [(), "次"], [("次",), "節"]):
            args = ["show", path, *names] + (["--until", until] if until else [])
            expected = run([TOOL, *args], self.dir).stdout.decode("utf-8")
            self.assertEqual(show(load(path), *names, until=until), expected, args)

    def test_set_front_matches_command(self):
        for text in (DOC, DOC.replace("\n", "\r\n"), "# 見出しだけ\n", ""):
            path = self.write("a.md", text)
            expected = run([TOOL, "front", path, "--set", "title=x", "--set-list", "tags=a,b"],
                           self.dir).stdout.decode("utf-8")
            self.assertEqual(set_front(text, values={"title": "x"}, lists={"tags": ["a", "b"]}), expected)

    def test_set_front_keeps_bom_and_accepts_nothing_to_set(self):
        self.assertEqual(set_front("\ufeff# a\n", values={"k": "v"}), '\ufeff---\nk: "v"\n---\n# a\n')
        self.assertEqual(set_front("\ufeff# a\n"), "\ufeff# a\n")

    def test_failures_are_md_yaml_error(self):
        path = self.write("a.md", DOC)
        dup = "---\nk: 1\nk: 2\n---\n"
        cases = {
            "読めないファイル": lambda: load(os.path.join(self.dir, "none.md")),
            "UTF-8 でない": lambda: load(self.write("b.md", b"\xff\xfe\x00")),
            "ない節": lambda: show(load(path), "ない"),
            "節の指定なし": lambda: show(load(path)),
            "使えない項目名": lambda: set_front(DOC, values={"a b": "x"}),
            "文字列でない値": lambda: set_front(DOC, values={"n": 1}),
            "一覧でない": lambda: set_front(DOC, lists={"tags": "ab"}),
            "重複する項目": lambda: set_front(dup, values={"k": "x"}),
        }
        for label, call in cases.items():
            with self.subTest(label=label), self.assertRaises(MdYamlError):
                call()


class Quiet(TempDir):
    def test_library_writes_nothing(self):
        """拡張子が .md でないファイルでも、失敗でも、標準出力と標準エラーは空。"""
        self.write("a.txt", DOC)
        code = (
            "from md_yaml import *\n"
            "d = load('a.txt'); toc(d); show(d, '節'); set_front(open('a.txt', encoding='utf-8').read(), values={'k': 'v'})\n"
            "for f in (lambda: load('none'), lambda: show(d, 'x')):\n"
            "    try:\n        f()\n    except MdYamlError:\n        pass\n"
        )
        p = run(["-c", code], self.dir)
        self.assertEqual((p.returncode, p.stdout, p.stderr), (0, b"", b""))

    def test_command_still_warns_about_extension(self):
        self.write("a.txt", DOC)
        for args in (["toc", "a.txt"], ["view", "a.txt"], ["show", "a.txt", "節"], ["front", "a.txt"]):
            p = run([TOOL, *args], self.dir)
            self.assertIn("拡張子が .md ではありません", p.stderr.decode("utf-8"), args)


class ProgramName(TempDir):
    def test_usage_shows_the_started_name(self):
        a = run([TOOL, "--help"], self.dir).stdout.decode("utf-8")
        self.assertIn("使い方: md-yaml.py {", a)
        b = run(["-m", "md_yaml", "--help"], self.dir).stdout.decode("utf-8")
        self.assertIn("使い方: md-yaml {", b)
        c = run(["-m", "md_yaml", "view", "--help"], self.dir).stdout.decode("utf-8")
        self.assertIn("md-yaml view", c)
        self.assertNotIn("md-yaml.py", c)


class Readme(unittest.TestCase):
    def test_python_example_runs(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            blocks = re.findall(r"^```python\n(.*?)^```$", f.read(), re.M | re.S)
        self.assertEqual(len(blocks), 1)
        for name in ("load", "toc", "show", "set_front", "MdYamlError"):
            self.assertIn(name, blocks[0])
        p = run(["-c", blocks[0]], ROOT)
        self.assertEqual((p.returncode, p.stderr), (0, b""), p.stderr.decode("utf-8", "replace"))


class Package(unittest.TestCase):
    """各ファイルは 200 行以下で、全ファイルと公開の関数・クラスに説明がある。"""

    def test_size_and_docstrings(self):
        sources = sorted(glob.glob(os.path.join(SRC, "md_yaml", "*.py")))
        self.assertGreaterEqual(len(sources), 6)
        for path in sources:
            with self.subTest(path=os.path.basename(path)):
                with open(path, encoding="utf-8") as f:
                    src = f.read()
                self.assertLessEqual(len(src.splitlines()), 200)
                invisible = [hex(ord(c)) for c in src if ord(c) in (0xA0, 0xFEFF, 0x2028, 0x2029, 0x85)]
                self.assertEqual(invisible, [], "目に見えない文字は" + chr(92) + "u の形で書く")
                tree = ast.parse(src)
                self.assertTrue(ast.get_docstring(tree), "ファイルの説明がない")
                nodes = list(tree.body)
                nodes += [m for c in tree.body if isinstance(c, ast.ClassDef) for m in c.body]
                for node in nodes:
                    if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and not node.name.startswith("_"):
                        self.assertTrue(ast.get_docstring(node), f"{node.name} の説明がない")


if __name__ == "__main__":
    unittest.main()
