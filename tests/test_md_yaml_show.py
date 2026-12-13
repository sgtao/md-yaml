"""md-yaml show の検査（ID・見出し名・--until・順序・不合格、改行と BOM の変種）。

期待値は手で書いた（tricky.md の内容を読んで書いた）。架空の見本だけを使う。
実行：python3 -m unittest discover -s tests
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "..", "md-yaml.py")
FIX = os.path.join(HERE, "fixtures")

# tricky.md の 1〜9 行（front matter から、本題の見出しの手前まで）
HEAD_9 = (
    "---\n"
    "tags: [a, b]\n"
    "# front matter の中の#\n"
    "---\n"
    "#tag は見出しではない\n"
    "前置きの文\n"
    "###### 深い見出し\n"
    "#  余分な空白の見出し  #\n"
    "\n"
)

# 本題（行 10〜25）。ID h1@0003
HONDAI = (
    "# 本題 ##\n"
    "本文 1\n"
    "\n"
    "```\n"
    "# コードの中\n"
    "## 囲みの中\n"
    "```\n"
    "\n"
    "### 段飛びの節\n"
    "本文 2\n"
    "\n"
    "## 重複\n"
    "本文 3\n"
    "\n"
    "## 重複\n"
    "本文 4\n"
)

# 深い見出し（行 7）。ID h6@0001
FUKAI = "###### 深い見出し\n"

# 重複（行 24）。ID h2@0006
JUU_6 = "## 重複\n本文 4\n"

CASES = [
    # (引数, 期待の出力（LF の見本）)
    (["h1@0003"], HONDAI),
    (["h2@0006"], JUU_6),
    (["--until", "本題", "h6@0001"], HEAD_9 + FUKAI),
    (["h2@0006", "h6@0001"], JUU_6 + FUKAI),
    (["--until", "h1@0003"], HEAD_9),
]

FAILS = [
    # (引数, 期待の終了コード, stderr に含む語)
    (["重複"], 1, "同じ名前の節が 2 件"),
    (["無い節"], 1, "見つからない"),
    (["h3@0005"], 1, "見つからない"),   # 0005 は深さ 2。深さ違いの ID
    (["h2@0099"], 1, "見つからない"),
]


def _run(folder, args):
    p = subprocess.run([sys.executable, TOOL, "show", "tricky.md", *args],
                       cwd=folder, capture_output=True)
    return p.returncode, p.stdout, p.stderr.decode("utf-8")


class ShowLF(unittest.TestCase):
    def test_cases(self):
        for args, want in CASES:
            with self.subTest(args=args):
                code, out, err = _run(FIX, args)
                self.assertEqual(code, 0, err)
                self.assertEqual(out, want.encode("utf-8"))

    def test_failures(self):
        for args, code_want, word in FAILS:
            with self.subTest(args=args):
                code, _, err = _run(FIX, args)
                self.assertEqual(code, code_want)
                self.assertIn(word, err)


class ShowVariants(unittest.TestCase):
    """改行・BOM・末尾改行なしでも、出力は LF の見本と同じ（CRLF は CRLF のまま出る）。"""

    def setUp(self):
        with open(os.path.join(FIX, "tricky.md"), "rb") as f:
            self.src = f.read()
        self.dir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.dir)

    def _variant(self, data):
        with open(os.path.join(self.dir, "tricky.md"), "wb") as f:
            f.write(data)
        for args, want in CASES:
            code, out, err = _run(self.dir, args)
            with self.subTest(args=args):
                self.assertEqual(code, 0, err)
                self.assertEqual(out, want.encode("utf-8"))

    def test_crlf_keeps_crlf_bytes(self):
        # CRLF の見本：期待値も改行を CRLF にそろえる
        crlf = self.src.replace(b"\n", b"\r\n")
        for args, want in CASES:
            with open(os.path.join(self.dir, "tricky.md"), "wb") as f:
                f.write(crlf)
            code, out, err = _run(self.dir, args)
            with self.subTest(args=args):
                self.assertEqual(code, 0, err)
                self.assertEqual(out, want.replace("\n", "\r\n").encode("utf-8"))

    def test_bom_is_not_printed(self):
        self._variant(b"\xef\xbb\xbf" + self.src)

    def test_no_final_newline_gets_one_newline(self):
        self._variant(self.src.rstrip(b"\n"))


if __name__ == "__main__":
    unittest.main()
