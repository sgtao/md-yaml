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
    """特殊な文字があっても、view と front の出力が YAML として読め、文字列が元と同じになること。"""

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

    def test_view_keeps_front_matter_with_other_line_breaks(self):
        """U+2028・U+2029・U+0085 を含む front matter は、view でも同じ内容に読める。"""
        for code in (0x2028, 0x2029, 0x85):
            c = chr(code)
            for label, fm in (("塊", "k: |\n  a" + c + "  b\n"), ("行区切り", "a: 1" + c + "b: 2\n"),
                              ("コメント", "# a" + c + "# b\nk: 1\n"), ("引用符", 'k: "a' + c + 'b"\n')):
                with self.subTest(code=hex(code), label=label):
                    path = self.write("---\n" + fm + "---\n# x\n")
                    before, view = load_all([fm, self.run_tool("view", path)])
                    self.assertIn("ok", before, before)
                    self.assertEqual(view.get("ok", {}).get("front_matter"), before["ok"], view)

    def test_command_does_not_write_values_that_are_not_utf8(self):
        path = self.write("---\nk: 1\n---\n")
        for flag in ("--set", "--set-list"):
            args = [sys.executable, TOOL, "front", path, flag, b"k=a\xffb", "-i"]
            p = subprocess.run(args, cwd=self.dir, capture_output=True)
            self.assertNotEqual(p.returncode, 0, flag)
            with open(path, "rb") as f:
                self.assertEqual(f.read(), b"---\nk: 1\n---\n", flag)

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
    "次の行の素の値の途中に引用符": "\n  Hits from the\n  '90s and more",
    "次の行の素の値の途中に括弧": "\n  see\n  [1 and\n  \"x",
    "次の行の塊": "\n  |\n  '90s\n  [x",
    "入れ子の下の素の値": "\n  sub:\n    Hits\n    '90s",
    "- だけの行の次の引用符": "\n-\n  \"a\nb\"\n-\n  [c,\nd]",
    "[ ] の中のタグの後の引用符": " [!!str \"a]\",\nb]",
    "[ ] の中のアンカーの後の引用符": " [&q 'a]',\nb]",
    "コメントと字下げしたコメント": " v\n# section\n  # detail",
}


@unittest.skipUnless(RUBY, "ruby がない")
class MultiLineValues(TempDir):
    """複数行の値の形と位置を変えて、どの項目を書き換えても、ほかの項目が変わらないこと。"""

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

    def test_later_quotes_do_not_swallow_keys(self):
        tail = "tags: [music]\nauthor: O'Brien\nnote: 'it''s'\nsay: \"x\"\n"
        for label, form in FORMS.items():
            with self.subTest(form=label):
                doc = "---\nk:" + form + "\n" + tail + "---\n"
                before, after = load_all([fm_of(doc), fm_of(set_front(doc, values={"k": "new"}))])
                self.assertEqual(after.get("ok"), dict(before["ok"], k="new"), after)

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

    def test_a_key_starting_with_a_hyphen_is_not_removed(self):
        self.assertEqual(set_front("---\na: 1\n-x: 2\n---\n", values={"a": "new"}), '---\na: "new"\n-x: 2\n---\n')

    def test_comment_lines_inside_the_old_value_are_kept(self):
        out = set_front("---\nk:\n  - a\n# memo\n  - b\nz: 1\n---\n", values={"k": "new"})
        self.assertEqual(out, '---\nk: "new"\n# memo\nz: 1\n---\n')

    def test_comments_that_stayed_before_still_stay(self):
        out = set_front("---\nk: v\n# section\n  # detail\nz: 1\n---\n", values={"k": "new"})
        self.assertEqual(out, '---\nk: "new"\n# section\n  # detail\nz: 1\n---\n')

    def test_broken_values_do_not_take_later_keys(self):
        """閉じていない引用符や括弧を直すときに、後ろの項目を巻き込まない。"""
        tails = ['z: 1\nw: "x"\n', "z: 1\nw: it's\n", "z: 1\nw: [x]\n", "z: 1\nw: a: b]\n"]
        for head in ('title: "abc', "title: 'tis the season", "title: [a,", "title: {a: 1,"):
            for tail in tails:
                with self.subTest(head=head, tail=tail):
                    out = set_front("---\n" + head + "\n" + tail + "---\n", values={"title": "new"})
                    self.assertEqual(out, '---\ntitle: "new"\n' + tail + "---\n")

    def test_mismatched_brackets_do_not_take_later_keys(self):
        for head, tail in (("title: {a: 1,", "z: a]\nw: 2\n"), ("title: [a,", "z: a}\nw: 2\n")):
            with self.subTest(head=head):
                out = set_front("---\n" + head + "\n" + tail + "---\n", values={"title": "new"})
                self.assertEqual(out, '---\ntitle: "new"\n' + tail + "---\n")

    def test_clean_looking_quote_in_a_plain_value(self):
        """素の値の中の引用符が、後ろの行できれいに閉じて見える形。"""
        doc = '---\nk: abc\n  "def\nz: 1\nw: x"\n---\n'
        before, after = load_all([fm_of(doc), fm_of(set_front(doc, values={"k": "new"}))])
        self.assertEqual(after.get("ok"), dict(before["ok"], k="new"), after)

    def test_hash_right_after_a_quote_is_not_a_comment(self):
        """閉じ忘れの直しで、後ろの "#fff" の引用符を閉じと取り違えない。"""
        for tail in ('z: 1\ncolor: "#fff"\nw: 2\n', "z: 1\ntag: '#a'\nw: 2\n"):
            head = 'title: "abc' if '"' in tail else "title: 'abc"
            with self.subTest(tail=tail):
                out = set_front("---\n" + head + "\n" + tail + "---\n", values={"title": "new"})
                self.assertEqual(out, '---\ntitle: "new"\n' + tail + "---\n")

    def test_next_line_plain_value_with_quotes_keeps_later_keys(self):
        doc = "---\ntitle:\n  Music of the\n  '90s\nauthor: ann\nbest: the Smiths'\n---\n"
        before, after = load_all([fm_of(doc), fm_of(set_front(doc, values={"title": "new"}))])
        self.assertEqual(after.get("ok"), dict(before["ok"], title="new"), after)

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
