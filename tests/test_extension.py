"""拡張子が .md でないファイルを読むと、警告を出して処理は続ける。

実行：python3 -m unittest discover -s tests
"""
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "..", "md-yaml.py")
BODY = "# 題\n本文\n"
WARNING = "拡張子が .md ではありません"


def run(args, data=None):
    p = subprocess.run([sys.executable, TOOL] + args, input=data, capture_output=True)
    return p.returncode, p.stdout.decode("utf-8"), p.stderr.decode("utf-8")


class ExtensionWarning(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def make(self, name):
        path = os.path.join(self.tmp.name, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(BODY)
        return path

    def test_every_command_warns_and_continues(self):
        path = self.make("memo.txt")
        for args in (["toc", path], ["view", path], ["show", path, "題"],
                     ["front", path, "--set", "a=b"]):
            with self.subTest(cmd=args[0]):
                code, out, err = run(args)
                self.assertEqual(code, 0)
                self.assertIn(WARNING, err)
                self.assertIn("題", out)
                self.assertNotIn("警告", out)

    def test_md_and_upper_case_md_do_not_warn(self):
        for name in ("a.md", "B.MD"):
            with self.subTest(name=name):
                code, _, err = run(["toc", self.make(name)])
                self.assertEqual((code, err), (0, ""))

    def test_toc_warns_only_for_the_other_file(self):
        md, txt = self.make("a.md"), self.make("b.txt")
        code, _, err = run(["toc", md, txt])
        self.assertEqual(code, 0)
        self.assertEqual(err.count(WARNING), 1)
        self.assertIn(txt, err)

    def test_stdin_does_not_warn(self):
        code, _, err = run(["front", "-", "--set", "a=b"], BODY.encode("utf-8"))
        self.assertEqual((code, err), (0, ""))


if __name__ == "__main__":
    unittest.main()
