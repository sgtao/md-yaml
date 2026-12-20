"""README.md の使用例（console の囲み）の出力が、実際の出力と同じか。

README の行が変わると toc の行番号も変わるので、ずれを見つける。
実行：python3 -m unittest discover -s tests
"""
import os
import re
import subprocess
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
BLOCK = re.compile(r"^```console\n\$ (.+?)\n(.*?)^```$", re.M | re.S)


class Links(unittest.TestCase):
    """README.md と SKILL.md の相対リンクの行き先が、実際にある。"""

    def test_relative_links_exist(self):
        for rel in ("README.md", "skills/md-yaml/SKILL.md", "CHANGELOG.md"):
            path = os.path.join(ROOT, rel)
            with open(path, encoding="utf-8") as f:
                text = f.read()
            for target in re.findall(r"\]\(([^)\s]+)\)", text):
                if re.match(r"[a-z]+:", target) or target.startswith("#"):
                    continue
                with self.subTest(file=rel, link=target):
                    self.assertTrue(os.path.exists(os.path.join(os.path.dirname(path), target.split("#")[0])))


class ReadmeExamples(unittest.TestCase):
    def test_every_console_example_matches(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            blocks = BLOCK.findall(f.read())
        self.assertGreaterEqual(len(blocks), 5)
        for command, expected in blocks:
            with self.subTest(command=command):
                self.assertTrue(command.startswith("python3 md-yaml.py "))
                shell = '"%s"%s' % (sys.executable, command[len("python3"):])
                p = subprocess.run(shell, shell=True, cwd=ROOT, capture_output=True)
                self.assertEqual(p.stderr.decode("utf-8"), "")
                self.assertEqual(p.stdout.decode("utf-8").rstrip("\n"), expected.rstrip("\n"))


if __name__ == "__main__":
    unittest.main()
