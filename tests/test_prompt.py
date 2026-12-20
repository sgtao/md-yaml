"""--prompt の文、SKILL.md の行数と決まり、プラグインの設定の検査。例は見本に対してそのまま実行する。

本文は架空のものだけ。実行：python3 -m unittest discover -s tests
"""
import json
import os
import re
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
sys.path.insert(0, HERE)

from test_help import MEMO, OTHER  # noqa: E402

CALL = "md-yaml"  # 利用者が打つ名前（-m md_yaml で起動して、この名前で出す）
COMMANDS = ["toc", "view", "show", "front", "restore"]

# SKILL.md に残す決まり（機能の決まり：残す項目）
SKILL_RULES = [
    "上書きしてよいかを確かめる",
    "名前だけの `uv tool install md-yaml` や `uvx md-yaml` は使わない",
    "入れる・取得するコマンドは、利用者に確かめてから実行する",
    "restore の戻し先に元のファイルを指定しない",
]
# --prompt に入れる決まり
PROMPT_RULES = [
    "シェルの > は、出力先に入力と同じファイル名を書くと、中身が消えます。",
    "見出しとして扱うのは # 〜 ###### の行だけ",
    "本文は要約・書き直しをせず、原文のまま抜き出す",
]


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


def missing(text, phrases):
    """文の中に無い決まりの一覧。空なら、すべてある。"""
    return [p for p in phrases if p not in text]


def run_tool(args, cwd=None):
    env = dict(os.environ, PYTHONPATH=SRC)
    return subprocess.run([sys.executable, "-m", "md_yaml", *args], capture_output=True, env=env, cwd=cwd)


class Prompt(unittest.TestCase):
    def setUp(self):
        p = run_tool(["--prompt"])
        self.assertEqual((p.returncode, p.stderr), (0, b""))
        self.text = p.stdout.decode("utf-8")

    def test_size(self):
        self.assertLessEqual(len(self.text.splitlines()), 100)
        self.assertLessEqual(max(len(x) for x in self.text.splitlines()), 120)
        self.assertNotIn("{p}", self.text)

    def test_rules_present(self):
        self.assertEqual(missing(self.text, PROMPT_RULES), [])

    def test_removed_rule_is_caught(self):
        # 壊した写し（1 つの決まりを消す）で、検査が不合格になることを確かめる
        broken = self.text.replace(PROMPT_RULES[0], "")
        self.assertEqual(missing(broken, PROMPT_RULES), [PROMPT_RULES[0]])

    def test_each_command_help_is_named(self):
        self.assertIn(f"{CALL} <コマンド> --help", self.text)
        for cmd in COMMANDS:
            self.assertIn(f"{cmd}", self.text)

    def test_examples_run_on_the_sample(self):
        examples = [x[2:] for x in self.text.splitlines() if x.startswith("  " + CALL + " ")]
        self.assertGreaterEqual(len(examples), 5)
        self.assertTrue(any(" -o " in x for x in examples))
        self.assertTrue(any(" -a " in x for x in examples))
        for command in examples:
            with self.subTest(command=command):
                d = tempfile.mkdtemp()
                self.addCleanup(shutil.rmtree, d)
                work = os.path.join(d, "work")
                bin_dir = os.path.join(d, "bin")
                os.mkdir(work)
                os.mkdir(bin_dir)
                for name, text in (("memo.md", MEMO), ("other.md", OTHER)):
                    with open(os.path.join(work, name), "w", encoding="utf-8") as f:
                        f.write(text)
                shim = os.path.join(bin_dir, "md-yaml")
                with open(shim, "w", encoding="utf-8") as f:
                    f.write('#!/bin/sh\nexec "%s" -m md_yaml "$@"\n' % sys.executable)
                os.chmod(shim, 0o755)
                env = dict(os.environ, PATH=bin_dir + os.pathsep + os.environ["PATH"], PYTHONPATH=SRC)
                p = subprocess.run(["sh", "-e", "-c", command], cwd=work, capture_output=True, env=env)
                self.assertEqual((p.returncode, p.stderr), (0, b""), command)


class Help(unittest.TestCase):
    """--help の行数（COLUMNS=80 で数える）。コマンドごとは 40 行、全体は 15 行まで。"""

    def out(self, args):
        env = dict(os.environ, PYTHONPATH=SRC, COLUMNS="80")
        p = subprocess.run([sys.executable, "-m", "md_yaml", *args], capture_output=True, env=env)
        self.assertEqual((p.returncode, p.stderr), (0, b""), args)
        return p.stdout.decode("utf-8")

    def test_top_help_is_at_most_15_lines(self):
        text = self.out(["--help"])
        self.assertLessEqual(len(text.splitlines()), 15)
        self.assertLessEqual(max(len(x) for x in text.splitlines()), 100)

    def test_command_help_is_at_most_40_lines(self):
        for cmd in COMMANDS:
            with self.subTest(cmd=cmd):
                text = self.out([cmd, "--help"])
                self.assertLessEqual(len(text.splitlines()), 40)
                self.assertLessEqual(max(len(x) for x in text.splitlines()), 100)


class Skill(unittest.TestCase):
    def setUp(self):
        self.text = read("skills", "md-yaml", "SKILL.md")

    def test_size(self):
        self.assertLessEqual(len(self.text.splitlines()), 50)
        self.assertLessEqual(len(self.text.encode("utf-8")), 4000)

    def test_points_to_prompt_and_help(self):
        for phrase in ("md-yaml --prompt", "md-yaml <コマンド> --help", "md-yaml --version"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.text)

    def test_rules_present(self):
        self.assertEqual(missing(self.text, SKILL_RULES), [])

    def test_removed_rule_is_caught(self):
        broken = self.text.replace(SKILL_RULES[0], "")
        self.assertEqual(missing(broken, SKILL_RULES), [SKILL_RULES[0]])


class Plugin(unittest.TestCase):
    def setUp(self):
        with open(os.path.join(ROOT, ".claude-plugin", "plugin.json"), encoding="utf-8") as f:
            self.plugin = json.load(f)
        with open(os.path.join(ROOT, ".claude-plugin", "marketplace.json"), encoding="utf-8") as f:
            self.market = json.load(f)

    def test_names_and_version_agree(self):
        self.assertEqual(self.plugin["name"], "md-yaml")
        self.assertEqual(self.market["name"], "md-yaml")
        entry = self.market["plugins"][0]
        self.assertEqual((entry["name"], entry["source"]), ("md-yaml", "./"))
        self.assertEqual(self.plugin["version"], re.search(r'^version = "(.+)"', read("pyproject.toml"), re.M).group(1))

    def test_validate_passes_and_catches_a_broken_source(self):
        if shutil.which("claude") is None:
            self.skipTest("claude コマンドがない")
        p = subprocess.run(["claude", "plugin", "validate", "--strict", ROOT], capture_output=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        os.makedirs(os.path.join(d, ".claude-plugin"))
        broken = dict(self.market)
        del broken["plugins"]  # 必須の項目を消す
        with open(os.path.join(d, ".claude-plugin", "marketplace.json"), "w", encoding="utf-8") as f:
            json.dump(broken, f)
        p = subprocess.run(["claude", "plugin", "validate", "--strict", d], capture_output=True)
        self.assertNotEqual(p.returncode, 0)


if __name__ == "__main__":
    unittest.main()
