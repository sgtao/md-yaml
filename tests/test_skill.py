"""SKILL.md の命令の例と、README の依頼文の例の検査。例は、見本に対してそのまま実行する。

本文は架空のものだけ。実行：python3 -m unittest discover -s tests
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)

from test_help import MEMO, OTHER  # noqa: E402


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


class Skill(unittest.TestCase):
    def setUp(self):
        self.blocks = re.findall(r"^```bash\n(.*?)^```$", read("skills", "md-yaml", "SKILL.md"), re.M | re.S)

    def sh(self, script):
        """md-yaml という名前で呼べるようにした一時フォルダで、例を実行する。"""
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        work, bin_dir = os.path.join(d, "work"), os.path.join(d, "bin")
        os.mkdir(work)
        os.mkdir(bin_dir)
        for name, text in (("memo.md", MEMO), ("other.md", OTHER)):
            with open(os.path.join(work, name), "w", encoding="utf-8") as f:
                f.write(text)
        cmd = os.path.join(bin_dir, "md-yaml")
        with open(cmd, "w", encoding="utf-8") as f:
            f.write('#!/bin/sh\nexec "%s" "%s" "$@"\n' % (sys.executable, os.path.join(ROOT, "md-yaml.py")))
        os.chmod(cmd, 0o755)
        env = dict(os.environ, PATH=bin_dir + os.pathsep + os.environ["PATH"])
        p = subprocess.run(["sh", "-e", "-c", script], cwd=work, capture_output=True, env=env)
        files = {}
        for name in os.listdir(work):
            with open(os.path.join(work, name), encoding="utf-8") as f:
                files[name] = f.read()
        return p.returncode, p.stdout.decode("utf-8"), p.stderr.decode("utf-8"), files

    def test_every_example_runs(self):
        self.assertGreaterEqual(len(self.blocks), 6)
        for script in self.blocks:
            with self.subTest(script=script):
                code, out, err, _ = self.sh(script)
                self.assertEqual((code, err), (0, ""))
                self.assertTrue(out.strip())

    def test_script_joins_the_parts_in_order_and_stops_on_failure(self):
        script = next(b for b in self.blocks if "set -eu" in b)
        files = self.sh(script)[3]
        head = MEMO[:MEMO.index("## 手順")]
        self.assertEqual(files["joined.md"], head + "\n---\n\n"
                         + "## まとめ\n\n結びの文\n\n" + "## 補足\n\n補足の文\n")
        code, _, err, files = self.sh(script.replace("まとめ", "無い節"))
        self.assertEqual(code, 1)
        self.assertIn("節が見つからない", err)
        self.assertNotIn("補足の文", files["joined.md"])

    def test_toc_line_in_the_text_is_real(self):
        self.assertIn("  h2@0002 概要 (L6)", self.sh("md-yaml toc memo.md")[1].split("\n"))
        self.assertIn("`  h2@0002 概要 (L6)`", read("skills", "md-yaml", "SKILL.md"))


class Requests(unittest.TestCase):
    def test_request_examples_name_the_inputs_parts_and_output(self):
        text = read("README.md")
        part = text[text.index("\n## LLM に頼むとき\n"):]
        part = part[:part.index("\n## ", 5)]
        found = re.findall(r"^```text\n(.*?)^```$", part, re.M | re.S)
        self.assertGreaterEqual(len(found), 2)
        for request in found:
            for label in ("対象：", "取り出す節：", "出力先："):
                self.assertRegex(request, r"(?m)^" + label + r".+", request)


if __name__ == "__main__":
    unittest.main()
