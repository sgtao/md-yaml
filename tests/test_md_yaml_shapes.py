"""md-yaml の検査（見出しの誤認・改行・BOM）。架空の見本だけを使う。

期待値は手で書いたもの（tricky.md の内容を読んで書いた）。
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

TRICKY_TOC = (
    "h6@0001 深い見出し (L7)\n"
    "h1@0002 余分な空白の見出し (L8)\n"
    "h1@0003 本題 (L10)\n"
    "  h3@0004 段飛びの節 (L18)\n"
    "  h2@0005 重複 (L21)\n"
    "  h2@0006 重複 (L24)\n"
)

TRICKY_VIEW = """file: "tricky.md"
front_matter:
  tags: [a, b]
  # front matter の中の#
preamble: |2-
  #tag は見出しではない
  前置きの文
sections:
  - id: "h6@0001"
    level: 6
    title: "深い見出し"
    line: 7
    lines: 0
    chars: 0
  - id: "h1@0002"
    level: 1
    title: "余分な空白の見出し"
    line: 8
    lines: 1
    chars: 0
  - id: "h1@0003"
    level: 1
    title: "本題"
    line: 10
    lines: 7
    chars: 24
    body: |2-
      本文 1

      ```
      # コードの中
      ## 囲みの中
      ```
    sections:
      - id: "h3@0004"
        level: 3
        title: "段飛びの節"
        line: 18
        lines: 2
        chars: 4
        body: |2-
          本文 2
      - id: "h2@0005"
        level: 2
        title: "重複"
        line: 21
        lines: 2
        chars: 4
        body: |2-
          本文 3
      - id: "h2@0006"
        level: 2
        title: "重複"
        line: 24
        lines: 1
        chars: 4
        body: |2-
          本文 4
"""


def run_in(folder, *args):
    p = subprocess.run([sys.executable, TOOL, *args], cwd=folder, capture_output=True)
    return p.returncode, p.stdout.decode("utf-8"), p.stderr.decode("utf-8")


class TrickyHeadings(unittest.TestCase):
    """囲みと front matter の中の #、#tag、閉じの #、H1 より前の H6、段の飛び、重複。"""

    def test_toc(self):
        code, out, _ = run_in(FIX, "toc", "tricky.md")
        self.assertEqual(code, 0)
        self.assertEqual(out, TRICKY_TOC)

    def test_view(self):
        code, out, _ = run_in(FIX, "view", "tricky.md")
        self.assertEqual(code, 0)
        self.assertEqual(out, TRICKY_VIEW)


class TrickyShapes(unittest.TestCase):
    """改行（LF・CRLF）・BOM・末尾改行なしで、結果が LF のときと同じになる。"""

    def setUp(self):
        with open(os.path.join(FIX, "tricky.md"), "rb") as f:
            self.src = f.read()
        self.dir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.dir)

    def _write(self, data):
        with open(os.path.join(self.dir, "tricky.md"), "wb") as f:
            f.write(data)

    def _check(self, data):
        self._write(data)
        code, out, err = run_in(self.dir, "toc", "tricky.md")
        self.assertEqual(code, 0, err)
        self.assertEqual(out, TRICKY_TOC)
        code, out, err = run_in(self.dir, "view", "tricky.md")
        self.assertEqual(code, 0, err)
        self.assertEqual(out, TRICKY_VIEW)

    def test_crlf(self):
        self._check(self.src.replace(b"\n", b"\r\n"))

    def test_bom(self):
        self._check(b"\xef\xbb\xbf" + self.src)

    def test_no_final_newline(self):
        self._check(self.src.rstrip(b"\n"))

    def test_bom_crlf_no_final_newline(self):
        self._check(b"\xef\xbb\xbf" + self.src.replace(b"\n", b"\r\n").rstrip(b"\r\n"))


class NotUtf8(unittest.TestCase):
    def test_non_utf8_is_exit_1(self):
        d = tempfile.mkdtemp()
        try:
            with open(os.path.join(d, "bad.md"), "wb") as f:
                f.write("# 見出し\n".encode("shift_jis"))
            code, _, err = run_in(d, "toc", "bad.md")
            self.assertEqual(code, 1)
            self.assertIn("UTF-8 でない", err)
        finally:
            shutil.rmtree(d)


if __name__ == "__main__":
    unittest.main()
