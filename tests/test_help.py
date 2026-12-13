"""--help の流れと使用例の検査。例は、見本に対してそのまま実行する。

本文は架空のものだけ。実行：python3 -m unittest discover -s tests
"""
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
SRC = os.path.join(ROOT, "src")
TOOL = os.path.join(ROOT, "md-yaml.py")

# 例で使うファイル名と節は、この見本に合わせる（ID は h1@0001 から順）
MEMO = "---\ntitle: 会議\n---\n# 打ち合わせ\n\n## 概要\n\n目的の文\n\n## 手順\n\n手順の文\n\n## まとめ\n\n結びの文\n"
OTHER = "# 別の資料\n\n## 補足\n\n補足の文\n"

# (起動の引数, ヘルプに出る呼び方)
STARTS = [([TOOL], "python3 md-yaml.py"), (["-m", "md_yaml"], "md-yaml")]
COMMANDS = ["toc", "view", "show", "front"]


def help_text(start, args):
    env = dict(os.environ, PYTHONPATH=SRC)
    p = subprocess.run([sys.executable, *start, *args], capture_output=True, env=env)
    assert p.returncode == 0 and not p.stderr, (args, p.returncode, p.stderr)
    return p.stdout.decode("utf-8")


def examples(text, heading):
    """heading で始まる行より後の、字下げ 2 つの行を命令として取り出す（# の行は説明）。"""
    lines = text.split("\n")
    at = next(i for i, x in enumerate(lines) if x.startswith(heading))
    return [x[2:] for x in lines[at + 1:] if x.startswith("  ") and not x.lstrip().startswith("#")]


class Help(unittest.TestCase):
    def sh(self, command, start, prog):
        """見本を置いた一時フォルダで、例を 1 つそのまま実行する。"""
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        for name, text in (("memo.md", MEMO), ("other.md", OTHER)):
            with open(os.path.join(d, name), "w", encoding="utf-8") as f:
                f.write(text)
        real = " ".join(shlex.quote(x) for x in [sys.executable, *start])
        env = dict(os.environ, PYTHONPATH=SRC)
        p = subprocess.run(["sh", "-ec", command.replace(prog, real)], cwd=d, capture_output=True, env=env)
        self.assertEqual((p.returncode, p.stderr), (0, b""), (command, p.stderr.decode("utf-8", "replace")))
        out = p.stdout.decode("utf-8")
        for name in os.listdir(d):
            if name == "joined.md":
                with open(os.path.join(d, name), encoding="utf-8") as f:
                    out += f.read()
        return out

    def test_flow_in_top_help(self):
        for start, prog in STARTS:
            for flag in ("--help", "-h"):
                text = help_text(start, [flag])
                self.assertIn("流れ: 調べる → 抜き出す → 結合する", text)
                steps = [text.index(x) for x in ("1. 調べる", "2. 抜き出す", "3. 結合する")]
                self.assertEqual(steps, sorted(steps))
            found = examples(help_text(start, ["--help"]), "流れ:")
            self.assertGreaterEqual(len(found), 3, found)
            for command in found:
                with self.subTest(prog=prog, command=command):
                    self.assertIn(prog + " ", command)
                    self.sh(command, start, prog)

    def test_each_command_has_two_examples_that_run(self):
        for start, prog in STARTS:
            for cmd in COMMANDS:
                found = examples(help_text(start, [cmd, "--help"]), "使用例:")
                self.assertGreaterEqual(len(found), 2, (cmd, found))
                for command in found:
                    with self.subTest(prog=prog, command=command):
                        self.assertIn(f"{prog} {cmd} ", command)
                        out = self.sh(command, start, prog)
                        if " -i" not in command:
                            self.assertTrue(out.strip(), "何も出ない例")

    def test_joined_file_holds_both_sections(self):
        """結合の例は、選んだ 2 つの節が 1 つのファイルに入る。"""
        found = [c for c in examples(help_text([TOOL], ["--help"]), "流れ:") if "joined.md" in c]
        self.assertTrue(found)
        out = self.sh(found[0], [TOOL], "python3 md-yaml.py")
        self.assertIn("目的の文", out)
        self.assertIn("補足の文", out)

    def test_view_help_says_heading_names_work(self):
        text = help_text([TOOL], ["view", "--help"])
        self.assertIn("ID の代わりに見出し名も書けます", text)
        self.assertIn("h<深さ>@<4 桁>", text)

    def test_wrong_command_keeps_short_usage(self):
        p = subprocess.run([sys.executable, TOOL, "nope"], capture_output=True)
        self.assertEqual((p.returncode, p.stdout), (2, b""))
        self.assertNotIn("流れ", p.stderr.decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
