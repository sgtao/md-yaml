"""view と front の出力を ruby が読めること（危ない文字、複数行の値の書き換え）の検査。

本文は架空のものだけ。ruby がなければ飛ばす。実行：python3 -m unittest discover -s tests
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
SRC = os.path.join(ROOT, "src")
TOOL = os.path.join(ROOT, "md-yaml.py")
sys.path.insert(0, SRC)

from md_yaml import MdYamlError, set_front  # noqa: E402

RUBY = shutil.which("ruby")
# 文字は chr() で作る（ソースに目に見えない文字を直接書かない）
EMOJI = chr(0x1F600)
DANGER = {
    "U+2028": chr(0x2028),
    "U+2029": chr(0x2029),
    "U+00A0 と絵文字": chr(0xA0) + EMOJI,
    "BOM と絵文字": chr(0xFEFF) + EMOJI,
    "制御文字 U+0001 と絵文字": chr(1) + EMOJI,
    "制御文字 U+007F と絵文字": chr(0x7F) + EMOJI,
    "制御文字 U+0085 と絵文字": chr(0x85) + EMOJI,
    "U+FFFE": chr(0xFFFE),
}

READ = ('require "yaml"; require "json"; '
        'puts JSON.generate(JSON.parse(STDIN.read).map { |t| '
        'begin; {"ok" => YAML.load(t)}; rescue => e; {"ng" => e.message}; end })')


def load_all(texts):
    """YAML の文の list を ruby で読む。読めないものは {"ng": 理由}。"""
    p = subprocess.run([RUBY, "-e", READ], input=json.dumps(texts).encode("ascii"), capture_output=True)
    assert p.returncode == 0, p.stderr.decode("utf-8", "replace")
    return json.loads(p.stdout.decode("utf-8"))


def fm_of(text):
    """文書の front matter の中身。"""
    lines = text.split("\n")
    assert lines[0] == "---", text
    return "\n".join(lines[1:lines.index("---", 1)]) + "\n"


class TempDir(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)

    def write(self, text, name="a.md"):
        path = os.path.join(self.dir, name)
        with open(path, "wb") as f:
            f.write(text.encode("utf-8"))
        return path

    def run_tool(self, *args):
        p = subprocess.run([sys.executable, TOOL, *args], cwd=self.dir, capture_output=True)
        self.assertEqual((p.returncode, p.stderr), (0, b""), p.stderr.decode("utf-8", "replace"))
        return p.stdout.decode("utf-8")


@unittest.skipUnless(RUBY, "ruby がない")
class DangerousCharacters(TempDir):
    """合格条件 10。"""

    def test_view_keeps_titles_and_body(self):
        for label, c in DANGER.items():
            with self.subTest(label=label):
                title, body, pre = "章" + c + "名", "本文" + c + "続き", "前" + c + "文"
                path = self.write(f"{pre}\n\n# {title}\n\n{body}\nつぎ\n")
                got = load_all([self.run_tool("view", path)])[0]
                self.assertIn("ok", got, got)
                node = got["ok"]["sections"][0]
                self.assertEqual((got["ok"]["preamble"], node["title"], node["body"]), (pre, title, body + "\nつぎ"))

    def test_view_keeps_values_in_front_matter(self):
        for label, c in DANGER.items():
            if c in (chr(0x2028), chr(0x2029), chr(0xFFFE)) or ord(c[0]) in (1, 0x7F, 0x85):
                continue  # 元の front matter に直接書くと、元が YAML として別の意味になる文字
            with self.subTest(label=label):
                value = "値" + c
                path = self.write(f'---\nk: "{value}"\n---\n# 章\n')
                got = load_all([self.run_tool("view", path)])[0]
                self.assertEqual(got.get("ok", {}).get("front_matter"), {"k": value}, got)

    def test_front_and_set_front_keep_values(self):
        for label, c in DANGER.items():
            with self.subTest(label=label):
                value = "値" + c + "終"
                path = self.write("# 章\n")
                out = self.run_tool("front", path, "--set", "t=" + value, "--set-list", "l=" + value + ",b")
                lib = set_front("# 章\n", values={"t": value}, lists={"l": [value, "b"]})
                for got in load_all([fm_of(out), fm_of(lib)]):
                    self.assertEqual(got.get("ok"), {"t": value, "l": [value, "b"]}, got)

    def test_other_text_is_written_as_is(self):
        """危ない文字だけを \\u の形にし、ほかの文字はそのまま出す。"""
        path = self.write("# 章" + chr(0xA0) + EMOJI + "\n")
        out = self.run_tool("view", path)
        self.assertIn('title: "章' + chr(92) + "u00a0" + EMOJI + '"', out)

    def test_library_rejects_surrogates_in_values(self):
        for kwargs in ({"values": {"k": chr(0xD800)}}, {"lists": {"k": [chr(0xDFFF)]}}):
            with self.subTest(kwargs=ascii(kwargs)), self.assertRaises(MdYamlError):
                set_front("# x\n", **kwargs)


# 書き換える項目の値の形。「k:」の後ろに続ける文字列
FORMS = {
    "一覧の途中の行頭コメント": "\n  - a\n# memo\n  - b",
    "行頭の一覧とコメント": "\n- a\n# memo\n\n# memo2\n- b",
    "2 行の [ ]": " [a,\nb]",
    "[ ] の中の括弧と引用符": " [\n'a]', # ]\n\"b[\"\n]",
    "2 行の { }": " {x: 1,\ny: 2}",
    "行頭に続く二重引用符": ' "a\nb"',
    "行頭に続く一重引用符": " 'a''\nb'",
    "項目に見える行を含む引用符": ' "a \\"\nz: x\nk: y"',
    "次の行から始まる引用符": '\n  "a\nb"',
    "次の行から始まる [ ]": "\n  [a,\nb]",
    "アンカー付き": " &x [a,\nb]",
    "タグ付き": " !!seq [a,\nb]",
    "塊の中の引用符と括弧": " |\n  it's [\n  \"x",
    "途中に引用符のある値": " it's [fine",
    "引用符で始まる続きの行": ' abc\n  "def',
    "入れ子の対応表": '\n  sub: "a\nb"\n  other: 1',
    "一覧の中の対応表": "\n- name: x\n  note: 'y\nz'",
    "後ろのコメントに引用符": ' v # "open',
    "後ろのコメントに括弧": " [a] # [",
    "入れ子の一覧": "\n  - [a,\nb]\n  - - 'c\nd'",
}


@unittest.skipUnless(RUBY, "ruby がない")
class MultiLineValues(TempDir):
    """合格条件 11。値の形と位置を変えて、どの項目を書き換えても、ほかの項目が変わらないこと。"""

    def documents(self):
        for label, form in FORMS.items():
            k = "k:" + form + "\n"
            yield label + "（先頭）", "---\n" + k + "z: 1\nw: two\n---\n# 章\n"
            yield label + "（中）", "---\nz: 1\n" + k + "# end\nw: two\n---\n# 章\n"
            yield label + "（末尾）", "---\nz: 1\nw: two\n" + k + "---\n# 章\n"

    def test_set_front(self):
        cases, texts = [], []
        for label, doc in self.documents():
            for newline in ("\n", "\r\n"):
                for key in ("k", "z", "w"):
                    text = doc.replace("\n", newline)
                    kwargs = {"lists": {key: ["n", "m"]}} if key == "w" else {"values": {key: "new"}}
                    try:
                        out = set_front(text, **kwargs)
                    except MdYamlError as e:
                        out = f"---\nfailed: '{e}'\n---\n"
                    cases.append((label, key, repr(newline)))
                    texts += [fm_of(text.replace("\r\n", "\n")), fm_of(out.replace("\r\n", "\n"))]
        results = load_all(texts)
        for i, (label, key, newline) in enumerate(cases):
            before, after = results[2 * i], results[2 * i + 1]
            with self.subTest(form=label, key=key, newline=newline):
                self.assertIn("ok", before, "見本が YAML でない")
                expected = dict(before["ok"], **{key: ["n", "m"] if key == "w" else "new"})
                self.assertEqual(after.get("ok"), expected, after)

    def test_command_and_inplace(self):
        for label in ("一覧の途中の行頭コメント", "2 行の [ ]", "行頭に続く二重引用符"):
            with self.subTest(form=label):
                text = "---\nk:" + FORMS[label] + "\nz: 1\n---\n# 章\n"
                for args in (["--set", "k=new"], ["--set-list", "k=n,m"]):
                    path = self.write(text)
                    expected = {"k": "new" if args[0] == "--set" else ["n", "m"], "z": 1}
                    out = self.run_tool("front", path, *args)
                    self.run_tool("front", path, *args, "-i")
                    with open(path, encoding="utf-8") as f:
                        written = f.read()
                    self.assertEqual(written, out)
                    self.assertEqual(load_all([fm_of(written)])[0].get("ok"), expected, written)

    def test_comment_lines_inside_the_old_value_are_kept(self):
        out = set_front("---\nk:\n  - a\n# memo\n  - b\nz: 1\n---\n", values={"k": "new"})
        self.assertEqual(out, '---\nk: "new"\n# memo\nz: 1\n---\n')

    def test_quote_inside_a_plain_value_does_not_reach_later_keys(self):
        doc = '---\nk: abc\n  "def\nz: "x"\nw: |\n  [\nv: "]"\n---\n'
        for key in ("k", "z", "w", "v"):
            with self.subTest(key=key):
                before, after = load_all([fm_of(doc), fm_of(set_front(doc, values={key: "new"}))])
                self.assertEqual(after.get("ok"), dict(before["ok"], **{key: "new"}), after)

    def test_unfinished_value_is_handled_as_before(self):
        """閉じていない値（もともと YAML でない）は、これまでどおり字下げで範囲を決める。"""
        out = set_front('---\ntitle: "abc\nz: 1\n---\n', values={"z": "2"})
        self.assertEqual(out, '---\ntitle: "abc\nz: "2"\n---\n')
        out = set_front('---\nk: [a,\nz: 1\n---\n', values={"k": "v"})
        self.assertEqual(out, '---\nk: "v"\nz: 1\n---\n')


if __name__ == "__main__":
    unittest.main()
