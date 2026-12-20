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
COMMANDS = ["toc", "view", "show", "front", "set", "restore"]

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
# 移し先の対応表：(0.0.4 の SKILL.md の行番号, 移し先, そこにある語句)
# 移し先は skill（SKILL.md）、prompt（--prompt）、help:<コマンド>（<コマンド> --help）。期待の語句は手で書く
CARRIED = [
    (8, "prompt", "原文が 1 文字も変わらず"),
    (13, "skill", "md-yaml --version"),
    (16, "skill", "`-o`・`-a` は 0.0.3 以上"),
    (17, "skill", "`view --lossless`・`restore` は 0.0.4 以上"),
    (18, "skill", "勝手に入れずに"),
    (18, "skill", "python3 /path/to/md-yaml/md-yaml.py"),
    (19, "skill", "md-yaml <コマンド> --help"),
    (23, "skill", "https://docs.astral.sh/uv/"),
    (26, "skill", "uv tool install https://github.com/sgtao/md-yaml/releases/latest/download/md-yaml.tar.gz"),
    (29, "skill", "uv tool upgrade md-yaml"),
    (29, "skill", "版が上がらなければ、上の命令をもう一度実行する"),
    (30, "skill", "uvx --isolated --refresh --from"),
    (30, "skill", "先に利用者に確かめる"),
    (31, "skill", "名前だけの `uv tool install md-yaml` や `uvx md-yaml` は使わない"),
    (37, "prompt", "本文を読む前に、まず"),
    (40, "prompt", "toc memo.md other.md"),
    (43, "help:toc", "ID 見出し名 (L行番号)"),
    (43, "help:toc", "ファイル名の行で区切る"),
    (45, "prompt", "節があるかどうかも、この一覧で確かめる"),
    (45, "prompt", "同じ名前の節"),
    (45, "prompt", "読めない"),
    (49, "help:show", "節の範囲は、子の節までを含みます"),
    (52, "help:show", "show memo.md 概要"),
    (53, "help:show", "show memo.md h2@0004 手順"),
    (54, "help:show", 'show memo.md "準備 と 確認"'),
    (55, "help:show", "show memo.md --until 手順"),
    (58, "prompt", "複数の節は、指定した順に並ぶ"),
    (59, "help:show", "--until の範囲を先に出し"),
    (60, "prompt", "子の節は 2 回出る"),
    (61, "prompt", "出力は必ず改行で終わる"),
    (61, "prompt", "--until の範囲も、次の節の手前の空行や区切り線までを含む"),
    (61, "prompt", "つなぎ目の空行を確かめる"),
    (65, "prompt", "最初の部分は -o、続きは -a で書く"),
    (69, "prompt", "set -eu"),
    (73, "prompt", "printf '\\n---\\n\\n' >> joined.md"),
    (74, "prompt", "show memo.md まとめ -a joined.md"),
    (75, "prompt", "show other.md 補足 -a joined.md"),
    (77, "prompt", "できたファイルを"),
    (80, "prompt", "途中で止まるようにする"),
    (81, "skill", "`-y` は、作り直してよい出力先だけに付ける"),
    (81, "skill", "上書きしてよいかを確かめる"),
    (82, "prompt", "-o はすでにあるファイルを聞かずに断り"),
    (82, "skill", "`-y` を足さず、利用者に確かめる"),
    (83, "prompt", "mkdir -p"),
    (84, "prompt", "結果は > ではなく -o・-a で書く"),
    (85, "prompt", "自動で入らない"),
    (86, "prompt", "空白を含む名前とパスは引用符で囲む"),
    (90, "prompt", "頼まれた節が、頼まれた順に"),
    (90, "prompt", "過不足なく"),
    (94, "prompt", "同じ名前の節が 2 つ以上あるときだけ ID を使う"),
    (94, "prompt", "使う直前の toc で確かめる"),
    (95, "prompt", "深さがそろわないことがある"),
    (96, "prompt", "CRLF と LF"),
    (97, "prompt", "Setext"),
    (101, "prompt", "写しで試してから書く"),
    (104, "help:front", "--set title=議事録 --set-list tags=会議,記録"),
    (105, "prompt", "cp memo.md memo-copy.md"),
    (106, "help:front", "cp memo.md memo-copy.md"),
    (107, "help:front", "front memo.md"),
    (108, "help:front", "--set title=議事録 -i"),
    (111, "help:front", "書き換える項目の行にあるコメントは消えます"),
    (111, "help:front", "文字列と文字列の一覧だけ"),
    (115, "help:view", "指定すればその節（子の節を含む）だけを出します"),
    (118, "help:view", "-o memo.yaml"),
    (119, "help:view", "view memo.md 概要 --fix-levels"),
    (122, "help:view", "id（元の Markdown の見出しを指す）は変えません"),
    (126, "prompt", "通常の view の出力は戻せない"),
    (129, "prompt", "view memo.md --lossless -o memo.yaml"),
    (130, "prompt", "restore memo.yaml -o memo-new.md"),
    (131, "prompt", "戻したら toc で確かめる"),
    (136, "help:restore", "heading と |2+ の行は変えません"),
    (136, "prompt", "塊の末尾の空行も本文の一部"),
    (137, "help:restore", "入れ子（sections の位置）も合わせます"),
    (138, "help:restore", "level・title・body の項目を並べます"),
    (139, "prompt", "本文に # の見出し行を書き足さない"),
    (140, "prompt", "理由と行番号を出して止まる"),
    (142, "help:restore", "戻し先に元のファイルを指定せず"),
    (142, "help:restore", "元の文書に上書きすると、ほかの内容がなくなります"),
    (146, "prompt", "終了コード"),
]
# 本文の行（見出し・空行・``` と、命令でないスクリプトの 1・2 行目を除く）。どれも対応表に要る
OLD_LINES = [8, 13, 16, 17, 18, 19, 23, 26, 29, 30, 31, 37, 40, 43, 45, 49, 52, 53, 54, 55, 58, 59, 60, 61,
             65, 69, 73, 74, 75, 77, 80, 81, 82, 83, 84, 85, 86, 90, 94, 95, 96, 97, 101, 104, 105, 106,
             107, 108, 111, 115, 118, 119, 122, 126, 129, 130, 131, 136, 137, 138, 139, 140, 142, 146]


def places():
    """対応表の移し先ごとの今の文。"""
    out = {"skill": read("skills", "md-yaml", "SKILL.md"),
           "prompt": run_tool(["--prompt"]).stdout.decode("utf-8")}
    for cmd in COMMANDS:
        out["help:" + cmd] = run_tool([cmd, "--help"]).stdout.decode("utf-8")
    return out


def carried_missing(where):
    return [(n, w, p) for n, w, p in CARRIED if p not in where[w]]


class CarriedOver(unittest.TestCase):
    def test_every_instruction_has_a_new_place(self):
        self.assertEqual(carried_missing(places()), [])

    def test_every_old_line_is_in_the_table(self):
        self.assertEqual(sorted({n for n, _, _ in CARRIED}), OLD_LINES)

    def test_a_missing_place_is_caught(self):
        where = places()
        where["prompt"] = where["prompt"].replace("子の節は 2 回出る", "")
        self.assertEqual(carried_missing(where), [(60, "prompt", "子の節は 2 回出る")])


def delete_section(yaml_text, start_id):
    """--prompt に書いた消し方：- id: の行から、字下げが同じか浅い次の行の手前まで。空になった sections: も消す。"""
    lines = yaml_text.split("\n")
    at = next(i for i, x in enumerate(lines) if x.strip() == f'- id: "{start_id}"')
    depth = len(lines[at]) - len(lines[at].lstrip())
    end = at + 1
    while end < len(lines) and (not lines[end].strip() or len(lines[end]) - len(lines[end].lstrip()) > depth):
        end += 1
    head, tail = lines[:at], lines[end:]
    sibling = bool(tail) and len(tail[0]) - len(tail[0].lstrip()) == depth
    if head[-1].strip() == "sections:" and not sibling:
        head = head[:-1]
    return "\n".join(head + tail)


class DeletingSections(unittest.TestCase):
    MD = "# T\n\n## A\n\na\n\n### A1\n\na1\n\n## B\n\nb\n"

    def restore(self, text):
        return subprocess.run([sys.executable, "-m", "md_yaml", "restore", "-"], input=text.encode("utf-8"),
                              capture_output=True, env=dict(os.environ, PYTHONPATH=SRC))

    def setUp(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        path = os.path.join(d, "m.md")
        with open(path, "w", encoding="utf-8") as f:
            f.write(self.MD)
        self.yaml = run_tool(["view", path, "--lossless"]).stdout.decode("utf-8")

    def test_the_written_way_restores(self):
        for start, want in (("h2@0002", "# T\n\n## B\n\nb\n"), ("h3@0003", "# T\n\n## A\n\na\n\n## B\n\nb\n")):
            with self.subTest(start=start):
                p = self.restore(delete_section(self.yaml, start))
                self.assertEqual((p.returncode, p.stdout.decode("utf-8")), (0, want), p.stderr.decode("utf-8"))

    def test_stopping_at_the_next_section_fails(self):
        # 前の書き方（次の節の手前まで）だと、子の節の行が残って止まる
        lines = self.yaml.split("\n")
        at, nxt = (next(i for i, x in enumerate(lines) if x.strip() == f'- id: "{n}"') for n in ("h2@0002", "h3@0003"))
        self.assertNotEqual(self.restore("\n".join(lines[:at] + lines[nxt:])).returncode, 0)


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

    def test_examples_run_in_order_in_one_folder(self):
        """例を上から順に 1 つのフォルダで実行しても、出力先がぶつかって止まらない。"""
        lines = [x[2:] for x in self.text.splitlines() if x.startswith("  " + CALL + " ") or x.startswith("  cp ")]
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        os.mkdir(os.path.join(d, "bin"))
        for name, text in (("memo.md", MEMO), ("other.md", OTHER)):
            with open(os.path.join(d, name), "w", encoding="utf-8") as f:
                f.write(text)
        shim = os.path.join(d, "bin", "md-yaml")
        with open(shim, "w", encoding="utf-8") as f:
            f.write('#!/bin/sh\nexec "%s" -m md_yaml "$@"\n' % sys.executable)
        os.chmod(shim, 0o755)
        env = dict(os.environ, PATH=os.path.join(d, "bin") + os.pathsep + os.environ["PATH"], PYTHONPATH=SRC)
        p = subprocess.run(["sh", "-e", "-c", "\n".join(lines)], cwd=d, capture_output=True, env=env)
        self.assertEqual((p.returncode, p.stderr.decode("utf-8", "replace")), (0, ""))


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
