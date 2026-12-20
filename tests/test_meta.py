"""set：view --lossless の YAML の節に項目を足し、restore で元に戻す。期待値は手で書く。"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
sys.path.insert(0, SRC)

from md_yaml.yamlread import read  # noqa: E402

RUBY = "/usr/bin/ruby"
# 引用符、コロン、#、改行、タブ、行区切り、BOM、絵文字、日本語、バックスラッシュ
SPECIAL_VALUES = ['a"b', "a: b # c", "# 見出し", "1 行目\n2 行目", "タブ\tあり", "a\u2028b\u2029c", "\ufeffx",
                  "\x85\x7f", "絵文字😀", "  前後の空白  ", "\\n は改行でない", "'単引用'", "- [x] {y}", "true", ""]

# 本文に、YAML の項目に見える行を入れる（書き換えが本文に触れないことを確かめる）
MD = ("# T\n\n## 概要\n\n- id: \"h2@0003\"\n  title: 偽物\n  meta:\n\n"
      "## 手順\n\na\n\n### 準備\n\nb\n\n## 準備\n\nc\n")

YAML = '''file: "m.md"
lossless: 1
front_matter: null
sections:
  - id: "h1@0001"
    level: 1
    title: "T"
    line: 1
    lines: 1
    chars: 0
    body: |2+

    sections:
      - id: "h2@0002"
        level: 2
        title: "概要"
        line: 3
        lines: 5
        chars: 33
        body: |2+

          - id: "h2@0003"
            title: 偽物
            meta:

      - id: "h2@0003"
        level: 2
        title: "手順"
        line: 9
        lines: 3
        chars: 1
        body: |2+

          a

        sections:
          - id: "h3@0004"
            level: 3
            title: "準備"
            line: 13
            lines: 3
            chars: 1
            body: |2+

              b

      - id: "h2@0005"
        level: 2
        title: "準備"
        line: 17
        lines: 2
        chars: 1
        body: |2+

          c
'''


def after_title(yaml_text, node_id, added):
    """id が node_id の節の title の行の後ろに、added（手で書いた行）を足した文。"""
    lines = yaml_text.split("\n")
    at = next(i for i, x in enumerate(lines) if x.lstrip() == f'- id: "{node_id}"' and lines[i + 1].lstrip().startswith("level:"))
    title = at + 2
    assert lines[title].lstrip().startswith("title:")
    return "\n".join(lines[:title + 1] + added + lines[title + 1:])


class Base(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d)
        self.write("m.md", MD)
        code, out, err = self.run_tool("view", "m.md", "--lossless")
        self.assertEqual((code, err), (0, ""))
        self.write("m.yaml", out)

    def run_tool(self, *args, stdin=None):
        p = subprocess.run([sys.executable, "-m", "md_yaml", *args], cwd=self.d, input=stdin,
                           capture_output=True, env=dict(os.environ, PYTHONPATH=SRC))
        return p.returncode, p.stdout.decode("utf-8"), p.stderr.decode("utf-8")

    def write(self, name, text):
        with open(os.path.join(self.d, name), "wb") as f:
            f.write(text.encode("utf-8"))

    def read(self, name):
        with open(os.path.join(self.d, name), "rb") as f:
            return f.read().decode("utf-8")


class SetString(Base):
    def test_the_sample_yaml_is_as_expected(self):
        # 下の期待値の土台（手で書いた YAML）が、今の view の出力と同じであること
        self.assertEqual(self.read("m.yaml"), YAML)

    def test_adds_under_meta_after_title(self):
        self.assertEqual(self.run_tool("set", "m.yaml", "h2@0002", "--set", "summary=要約です", "-i"), (0, "", ""))
        want = after_title(YAML, "h2@0002", ["        meta:", '          summary: "要約です"'])
        self.assertEqual(self.read("m.yaml"), want)

    def test_without_i_prints_and_keeps_the_file(self):
        code, out, err = self.run_tool("set", "m.yaml", "手順", "--set", "summary=s")
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(out, after_title(YAML, "h2@0003", ["        meta:", '          summary: "s"']))
        self.assertEqual(self.read("m.yaml"), YAML)

    def test_adds_a_second_item_and_replaces_the_same_name(self):
        self.run_tool("set", "m.yaml", "h3@0004", "--set", "summary=1 回目", "-i")
        self.run_tool("set", "m.yaml", "h3@0004", "--set", "owner=佐藤", "-i")
        self.assertEqual(self.run_tool("set", "m.yaml", "h3@0004", "--set", 'summary=a: "b" # c', "-i")[0], 0)
        want = after_title(YAML, "h3@0004", [
            "            meta:", '              summary: "a: \\"b\\" # c"', '              owner: "佐藤"'])
        self.assertEqual(self.read("m.yaml"), want)

    def test_output_file_is_not_overwritten_without_y(self):
        self.write("out.yaml", "keep\n")
        code, out, err = self.run_tool("set", "m.yaml", "手順", "--set", "summary=s", "-o", "out.yaml")
        self.assertEqual((code, out), (1, ""))
        self.assertIn("-y", err)
        self.assertEqual(self.read("out.yaml"), "keep\n")
        self.assertEqual(self.run_tool("set", "m.yaml", "手順", "--set", "summary=s", "-o", "new.yaml"), (0, "", ""))
        self.assertIn('summary: "s"', self.read("new.yaml"))


class ListAndUnset(Base):
    def test_set_list_adds_and_replaces(self):
        self.assertEqual(self.run_tool("set", "m.yaml", "手順", "--set", "keywords=old", "-i"), (0, "", ""))
        self.assertEqual(self.run_tool("set", "m.yaml", "手順", "--set-list", "keywords=a,b c",
                                       "--set-list", "none=", "-i"), (0, "", ""))
        want = after_title(YAML, "h2@0003", [
            "        meta:", '          keywords: ["a", "b c"]', "          none: []"])
        self.assertEqual(self.read("m.yaml"), want)

    def test_unset_removes_the_line_and_the_empty_meta(self):
        self.run_tool("set", "m.yaml", "手順", "--set", "summary=s", "--set-list", "keywords=a,b", "-i")
        self.assertEqual(self.run_tool("set", "m.yaml", "手順", "--unset", "summary", "-i"), (0, "", ""))
        self.assertEqual(self.read("m.yaml"),
                         after_title(YAML, "h2@0003", ["        meta:", '          keywords: ["a", "b"]']))
        self.assertEqual(self.run_tool("set", "m.yaml", "手順", "--unset", "keywords", "-i"), (0, "", ""))
        self.assertEqual(self.read("m.yaml"), YAML)

    def test_removing_everything_gives_the_original_bytes(self):
        for yaml_text in (YAML, YAML.replace("\n", "\r\n"), "\ufeff" + YAML):
            with self.subTest(start=repr(yaml_text[:12])):
                self.write("m.yaml", yaml_text)
                for ref in ("h2@0002", "h3@0004", "h2@0005"):
                    self.assertEqual(self.run_tool("set", "m.yaml", ref, "--set", "summary=s",
                                                   "--set-list", "k=a,b", "-i"), (0, "", ""))
                self.assertNotEqual(self.read("m.yaml"), yaml_text)
                for ref in ("h2@0005", "h2@0002", "h3@0004"):
                    self.assertEqual(self.run_tool("set", "m.yaml", ref, "--unset", "k",
                                                   "--unset", "summary", "-i"), (0, "", ""))
                self.assertEqual(self.read("m.yaml"), yaml_text)

    def test_set_and_unset_in_one_command(self):
        self.run_tool("set", "m.yaml", "手順", "--set", "a=1", "--set", "b=2", "-i")
        self.assertEqual(self.run_tool("set", "m.yaml", "手順", "--unset", "a", "--set", "c=3", "-i"), (0, "", ""))
        self.assertEqual(self.read("m.yaml"),
                         after_title(YAML, "h2@0003", ["        meta:", '          b: "2"', '          c: "3"']))

    def test_without_options_shows_the_items(self):
        code, out, err = self.run_tool("set", "m.yaml", "手順")
        self.assertEqual((code, out), (0, ""))
        self.assertIn("項目がない", err)  # 何も出ない理由を、標準エラーで知らせる
        self.run_tool("set", "m.yaml", "手順", "--set", "summary=要約", "--set-list", "keywords=a,b", "-i")
        before = self.read("m.yaml")
        self.assertEqual(self.run_tool("set", "m.yaml", "h2@0003"),
                         (0, 'summary: "要約"\nkeywords: ["a", "b"]\n', ""))
        self.assertEqual(self.read("m.yaml"), before)


class Values(Base):
    def test_special_values_read_back(self):
        args = ["set", "m.yaml", "手順"]
        for i, value in enumerate(SPECIAL_VALUES):
            args += ["--set", f"v{i}={value}"]
        items = [x for x in SPECIAL_VALUES if "," not in x]
        args += ["--set-list", "日本語=" + ",".join(items), "-i"]
        self.assertEqual(self.run_tool(*args), (0, "", ""))
        want = {f"v{i}": v for i, v in enumerate(SPECIAL_VALUES)}
        want["日本語"] = items
        node = read(self.read("m.yaml"), "m.yaml")["sections"][0]["sections"][1]
        self.assertEqual(node["meta"], want)
        self.assertEqual(self.run_tool("restore", "m.yaml")[:2], (0, MD))
        if not os.path.exists(RUBY):
            self.skipTest("/usr/bin/ruby が無い")
        p = subprocess.run(
            [RUBY, "-E", "utf-8", "-ryaml", "-rjson", "-e",
             'print JSON.generate(YAML.load_file("m.yaml")["sections"][0]["sections"][1]["meta"])'],
            cwd=self.d, capture_output=True)
        self.assertEqual(p.returncode, 0, p.stderr.decode("utf-8", "replace"))
        self.assertEqual(json.loads(p.stdout.decode("utf-8")), want)


class Readme(Base):
    def test_commands_in_the_section_run_as_written(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            text = f.read()
        section = text.split("\n## 節に項目を付ける\n", 1)[1].split("\n## ", 1)[0]
        script = "\n".join(re.findall(r"^```bash\n(.*?)^```$", section, re.M | re.S))
        for word in ("view ", "--set ", "--set-list ", "--unset ", "restore "):
            self.assertIn(word, script)
        memo = "# 打ち合わせ\n\n## 概要\n\nあ\n\n## 手順\n\nい\n"
        self.write("memo.md", memo)
        real = f"'{sys.executable}' -m md_yaml"
        p = subprocess.run(["sh", "-e", "-c", script.replace("python3 md-yaml.py", real)], cwd=self.d,
                           capture_output=True, env=dict(os.environ, PYTHONPATH=SRC))
        self.assertEqual(p.returncode, 0, p.stderr.decode("utf-8", "replace"))
        self.assertIn("summary:", p.stdout.decode("utf-8"))
        self.assertEqual(self.read("memo-new.md"), memo)


class Restore(Base):
    def roundtrip(self, md):
        self.write("m.md", md)
        self.write("m.yaml", self.run_tool("view", "m.md", "--lossless")[1])
        for ref in ("h2@0002", "h3@0004"):
            self.assertEqual(self.run_tool("set", "m.yaml", ref, "--set", "summary=s", "-i"), (0, "", ""))
        code, out, err = self.run_tool("restore", "m.yaml", "-o", "back.md")
        self.assertEqual((code, out), (0, ""))
        self.assertIn("meta の項目は Markdown に書きません（2 節）", err)
        self.assertEqual(self.read("back.md"), md)

    def test_same_bytes_as_the_original(self):
        self.roundtrip(MD)

    def test_crlf_bom_and_no_final_newline(self):
        self.roundtrip("\ufeff" + MD.replace("\n", "\r\n")[:-2])

    def test_no_note_without_meta(self):
        self.assertEqual(self.run_tool("restore", "m.yaml"), (0, MD, ""))

    def test_crlf_yaml_keeps_crlf(self):
        self.write("m.yaml", YAML.replace("\n", "\r\n"))
        self.assertEqual(self.run_tool("set", "m.yaml", "手順", "--set", "summary=s", "-i"), (0, "", ""))
        want = after_title(YAML, "h2@0003", ["        meta:", '          summary: "s"']).replace("\n", "\r\n")
        self.assertEqual(self.read("m.yaml"), want)


class Refused(Base):
    def refused(self, args, code, word, name="m.yaml"):
        before = self.read(name)
        got = self.run_tool("set", *args)
        self.assertEqual(got[:2], (code, ""), got)
        self.assertIn(word, got[2])
        self.assertEqual(self.read(name), before)

    def test_refused_arguments_keep_the_file(self):
        self.refused(["m.yaml", "h9@0009", "--set", "a=1", "-i"], 1, "節がない")
        self.refused(["m.yaml", "準備", "--set", "a=1", "-i"], 1, "h3@0004, h2@0005")
        self.refused(["m.yaml", "手順", "--set", "a b=1", "-i"], 2, "項目名が使えない")
        self.refused(["m.yaml", "手順", "-i"], 2, "--set")
        self.refused(["m.yaml", "手順", "--unset", "nothing", "-i"], 1, "項目がない: nothing")
        self.refused(["m.yaml", "手順", "--set", "a=1", "--unset", "a", "-i"], 2, "両方")
        self.refused(["m.yaml", "手順", "--set-list", "a b=1", "-i"], 2, "項目名が使えない")
        self.refused(["m.yaml", "手順", "--unset", "a b", "-i"], 2, "項目名が使えない")
        self.refused(["m.yaml", "手順", "--set", "novalue", "-i"], 2, "項目=値")
        self.refused(["m.yaml", "手順", "--set", "a=1", "-i", "-o", "x.yaml"], 2, "-i")
        self.refused(["m.yaml", "手順", "--set-list", "k=a", "--set", "k=b", "-i"], 2, "2 回")
        self.refused(["m.yaml", "手順", "--set", "k=a", "--set", "k=b", "-i"], 2, "2 回")

    def test_names_that_yaml_reads_as_other_types_are_refused(self):
        for name in ("1", "true", "Yes", "NO", "on", "null", "~", "0x1F", "<<", "-a", ".5", ".inf", "2026-01-02",
                     "1e3", "1_000", "12:30", "="):
            with self.subTest(name=name):
                self.refused(["m.yaml", "手順", f"--set={name}=v", "-i"], 2, "項目名が使えない")
        for name in ("keywords", "日本語", "a1", "x-y", "summary_2", "v1.0"):
            with self.subTest(ok=name):
                self.assertEqual(self.run_tool("set", "m.yaml", "手順", "--set", f"{name}=v", "-i"), (0, "", ""))
        self.refused(["m.yaml", "手順", "--set", "a=1", "-a", "other.yaml"], 2, "set では -a を使えない")
        self.refused(["-", "手順", "--set", "a=1", "-i"], 2, "標準入力")

    def test_normal_view_output_is_refused(self):
        self.write("n.yaml", self.run_tool("view", "m.md")[1])
        self.refused(["n.yaml", "手順", "--set", "a=1", "-i"], 1, "--lossless", name="n.yaml")

    def test_broken_meta_and_unknown_keys_stop_with_the_line(self):
        for added, word in (
                (["        meta:", "          summary: 引用符なし"], "meta の値"),
                (["        meta:", "          summary: 1"], "meta の値"),
                (["        meta: {}"], "meta の下"),
                (["        meta: []"], "meta の下"),
                (['        meta: ""'], "meta の下"),
                (["        meta: abc"], "meta の下"),
                (["        meta:  # 注"], "meta の下"),
                (["        meta:", '          k: ["a", 1]'], "meta の値"),
                (["        meta:", '          k: {"a": "b"}'], "meta の値"),
                (["        meta:", "          - a"], "項目名: 値"),
                (["        meta:"], "meta の中身がない"),
                (["        meta:", '          summary: "a"', '          summary: "b"'], "同じ項目"),
                (['        summary: "meta の外"'], "知らない項目")):
            with self.subTest(added=added):
                self.write("bad.yaml", after_title(YAML, "h2@0003", added))
                code, out, err = self.run_tool("restore", "bad.yaml")
                self.assertEqual((code, out), (1, ""))
                self.assertRegex(err, r"bad\.yaml:\d+: ")
                self.assertIn(word, err)


if __name__ == "__main__":
    unittest.main()
