"""--prompt の文、SKILL.md の行数と決まり、プラグインの設定の検査。例は見本に対してそのまま実行する。

本文は架空のものだけ。実行：python3 -m unittest discover -s tests
"""
import json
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
    "`-y` は、作り直してよい出力先だけに付ける",
    "`-y` を足さず、利用者に確かめる",
    "`front` の `-i` は、先に写しで試してから書く",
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


# 0.0.4 の SKILL.md の命令と注意の移し先（条件 3）。どれも、移し先の文に入っていること。
CARRIED = [
    ("prompt", "--version で版を確かめる"),
    ("prompt", "0.0.5 より古い"),
    ("prompt", "uv tool upgrade md-yaml を利用者に示し"),
    ("skill", "uv tool install https://github.com/sgtao/md-yaml/releases/latest/download/md-yaml.tar.gz"),
    ("skill", "名前だけの `uv tool install md-yaml` や `uvx md-yaml` は使わない"),
    ("skill", "uvx --isolated --refresh"),
    ("skill", "入れる・取得するコマンドは、利用者に確かめてから実行する"),
    ("prompt", "ID 見出し名 (L行番号)"),
    ("prompt", "ファイルは複数渡せる"),
    ("prompt", "ID か見出し名（完全一致）"),
    ("prompt", "--until 節 は、先頭から節の手前まで"),
    ("prompt", "子の節は 2 回出る"),
    ("prompt", "区切り線（---）や空行は自動で入らない"),
    ("prompt", "set -eu"),
    ("prompt", "つなぎ目の空行を確かめる"),
    ("prompt", "-y は、作り直してよい出力先だけに付ける"),
    ("prompt", "-y を足さず、利用者に確かめる"),
    ("prompt", "出力先のフォルダは作られない"),
    ("prompt", "シェルの > は、出力先に入力と同じファイル名を書くと、中身が消えます。"),
    ("prompt", "下線の見出し（Setext 形式）は対象外"),
    ("prompt", "改行コードは元のまま"),
    ("prompt", "拡張子が .md でないファイルは"),
    ("prompt", "文字列と文字列の一覧だけ扱う"),
    ("prompt", "写しで試してから書く"),
    ("prompt", "--fix-levels で深さの飛びをつめる"),
    ("prompt", "body: |2+"),
    ("prompt", "heading は直さない"),
    ("prompt", "summary など新しい項目は足せない"),
    ("prompt", "0 は成功、1 は失敗"),
    ("skill", "上書きしてよいかを確かめる"),
    ("skill", "restore の戻し先に元のファイルを指定しない"),
    ("skill", "python3 /path/to/md-yaml/md-yaml.py"),
    ("skill", "版が上がらなければ、上の命令をもう一度実行する"),
    ("skill", "`-y` を足さず、利用者に確かめる"),
    ("prompt", "本文を読む前に、まず"),
    ("prompt", "節があるかどうかも、この一覧で確かめる"),
    ("prompt", "複数の節は、指定した順に並ぶ"),
    ("prompt", "区切り線（---）も、元のまま出る"),
    ("prompt", "-o はすでにあるファイルを聞かずに断り"),
    ("prompt", "結果は > ではなく -o・-a で書く"),
    ("prompt", "同じ名前の節が 2 つ以上あるときだけ ID を使う"),
    ("prompt", "深さがそろわないことがある"),
    ("prompt", "通常の view の出力は戻せない"),
    ("prompt", "|2+ の行は変えない"),
    ("prompt", "入れ子（sections の位置）も合わせる"),
    ("prompt", "元の文書に上書きすると、ほかの内容がなくなる"),
    ("prompt", "printf '\\n---\\n\\n' >> joined.md"),
    ("prompt", "読めない"),
]


def carried_missing(prompt_text, skill_text):
    """移し先に無い項目の一覧。空なら、すべて移っている。"""
    where = {"prompt": prompt_text, "skill": skill_text}
    return [(w, p) for w, p in CARRIED if p not in where[w]]


class CarriedOver(unittest.TestCase):
    def test_every_instruction_has_a_new_place(self):
        prompt = run_tool(["--prompt"]).stdout.decode("utf-8")
        skill = read("skills", "md-yaml", "SKILL.md")
        self.assertEqual(carried_missing(prompt, skill), [])

    def test_a_missing_place_is_caught(self):
        prompt = run_tool(["--prompt"]).stdout.decode("utf-8")
        skill = read("skills", "md-yaml", "SKILL.md")
        broken = prompt.replace("子の節は 2 回出る", "")
        self.assertEqual(carried_missing(broken, skill), [("prompt", "子の節は 2 回出る")])


class ReadmePlugin(unittest.TestCase):
    """README の /plugin の例（条件 8）。命令の名前は、2 つの設定ファイルと一致すること。"""

    def setUp(self):
        self.readme = read("README.md")
        with open(os.path.join(ROOT, ".claude-plugin", "plugin.json"), encoding="utf-8") as f:
            name = json.load(f)["name"]
        with open(os.path.join(ROOT, ".claude-plugin", "marketplace.json"), encoding="utf-8") as f:
            market = json.load(f)["name"]
        self.required = [
            f"/plugin marketplace add sgtao/{market}",
            f"/plugin install {name}@{market}",
            f"claude plugin marketplace add sgtao/{market}",
            f"claude plugin install {name}@{market}",
            f"/{name}:{name}",
            "コマンドは別に入れ",
            "二重に読み込まれ",
        ]

    def test_commands_and_names_are_in_the_readme(self):
        self.assertEqual(missing(self.readme, self.required), [])

    def test_removed_command_is_caught(self):
        broken = self.readme.replace(self.required[1], "")
        self.assertEqual(missing(broken, self.required), [self.required[1]])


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
        self.assertIn(f"{CALL} <コマンド> --help を読む（{'・'.join(COMMANDS)}）", self.text)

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
        for rule in SKILL_RULES:
            with self.subTest(rule=rule):
                self.assertEqual(missing(self.text.replace(rule, ""), SKILL_RULES), [rule])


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

    def test_changelog_starts_with_its_title(self):
        # 版の節を表題より前に書くと、ここで不合格になる
        self.assertTrue(read("CHANGELOG.md").startswith("# CHANGELOG\n"))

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
