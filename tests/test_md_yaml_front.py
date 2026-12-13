"""md-yaml front の検査（追加・更新、他の行は変えない、-i の扱い、不合格）。

期待値は手で書いた（fixtures/front.md を読んで書いた）。架空の見本だけを使う。
実行：python3 -m unittest discover -s tests
"""
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "..", "md-yaml.py")
FIX = os.path.join(HERE, "fixtures")
RUBY = "/usr/bin/ruby"

ORIG = (
    "---\n"
    "title: 架空のメモ\n"
    "tags:\n"
    "- a\n"
    "- b\n"
    "date: 2026-12-13\n"
    "note: |\n"
    "  続きの行\n"
    "  二行目\n"
    "---\n"
    "本文です\n"
)

# 手で書いた期待値
PRINT_ONLY = "title: 架空のメモ\ntags:\n- a\n- b\ndate: 2026-12-13\nnote: |\n  続きの行\n  二行目\n"
SET_TITLE = (
    "---\n"
    'title: "新しい"\n'
    "tags:\n- a\n- b\n"
    "date: 2026-12-13\n"
    "note: |\n  続きの行\n  二行目\n"
    "---\n本文です\n"
)
SET_LIST_TAGS = (
    "---\n"
    "title: 架空のメモ\n"
    'tags: ["x", "y"]\n'
    "date: 2026-12-13\n"
    "note: |\n  続きの行\n  二行目\n"
    "---\n本文です\n"
)
SET_NOTE = (
    "---\n"
    "title: 架空のメモ\n"
    "tags:\n- a\n- b\n"
    "date: 2026-12-13\n"
    'note: "値"\n'
    "---\n本文です\n"
)
ADD_AUTHOR = (
    "---\n"
    "title: 架空のメモ\n"
    "tags:\n- a\n- b\n"
    "date: 2026-12-13\n"
    "note: |\n  続きの行\n  二行目\n"
    'author: "山田: 太郎 #1"\n'
    "---\n本文です\n"
)
NEW_FM = '---\ntitle: "x"\n---\n本文だけ\n'


def run(folder, args, stdin=None):
    p = subprocess.run([sys.executable, TOOL, *args], cwd=folder,
                       input=stdin, capture_output=True)
    return p.returncode, p.stdout, p.stderr.decode("utf-8")


class FrontBase(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.dir)

    def put(self, name, data):
        path = os.path.join(self.dir, name)
        with open(path, "wb") as f:
            f.write(data)
        return path

    def read(self, name):
        with open(os.path.join(self.dir, name), "rb") as f:
            return f.read()


class FrontPrintAndSet(FrontBase):
    def setUp(self):
        super().setUp()
        self.f = self.put("front.md", ORIG.encode("utf-8"))

    def test_print_only_shows_front_matter_items(self):
        code, out, err = run(self.dir, ["front", "front.md"])
        self.assertEqual(code, 0, err)
        self.assertEqual(out, PRINT_ONLY.encode("utf-8"))

    def test_set_replaces_scalar_line_only(self):
        code, out, err = run(self.dir, ["front", "front.md", "--set", "title=新しい"])
        self.assertEqual(code, 0, err)
        self.assertEqual(out, SET_TITLE.encode("utf-8"))

    def test_set_list_replaces_item_with_its_list_lines(self):
        code, out, err = run(self.dir, ["front", "front.md", "--set-list", "tags=x,y"])
        self.assertEqual(code, 0, err)
        self.assertEqual(out, SET_LIST_TAGS.encode("utf-8"))

    def test_set_replaces_block_scalar_and_its_continuation(self):
        code, out, err = run(self.dir, ["front", "front.md", "--set", "note=値"])
        self.assertEqual(code, 0, err)
        self.assertEqual(out, SET_NOTE.encode("utf-8"))

    def test_new_key_is_added_at_end_and_value_with_colon_and_hash(self):
        code, out, err = run(self.dir, ["front", "front.md", "--set", "author=山田: 太郎 #1"])
        self.assertEqual(code, 0, err)
        self.assertEqual(out, ADD_AUTHOR.encode("utf-8"))

    def test_no_front_matter_gets_one(self):
        self.put("plain.md", "本文だけ\n".encode("utf-8"))
        code, out, err = run(self.dir, ["front", "plain.md", "--set", "title=x"])
        self.assertEqual(code, 0, err)
        self.assertEqual(out, NEW_FM.encode("utf-8"))

    def test_no_front_matter_and_no_set_prints_nothing(self):
        self.put("plain.md", "本文だけ\n".encode("utf-8"))
        code, out, _ = run(self.dir, ["front", "plain.md"])
        self.assertEqual(code, 0)
        self.assertEqual(out, b"")

    def test_without_i_the_file_is_not_changed(self):
        run(self.dir, ["front", "front.md", "--set", "title=新しい"])
        self.assertEqual(self.read("front.md"), ORIG.encode("utf-8"))

    def test_crlf_keeps_other_lines_byte_for_byte(self):
        crlf = ORIG.replace("\n", "\r\n").encode("utf-8")
        self.put("crlf.md", crlf)
        code, out, err = run(self.dir, ["front", "crlf.md", "--set", "title=新しい"])
        self.assertEqual(code, 0, err)
        self.assertEqual(out, SET_TITLE.replace("\n", "\r\n").encode("utf-8"))


class FrontInPlace(FrontBase):
    def test_i_writes_the_change(self):
        self.put("front.md", ORIG.encode("utf-8"))
        code, _, err = run(self.dir, ["front", "front.md", "--set", "title=新しい", "-i"])
        self.assertEqual(code, 0, err)
        self.assertEqual(self.read("front.md"), SET_TITLE.encode("utf-8"))

    def test_i_keeps_bom(self):
        self.put("bom.md", b"\xef\xbb\xbf" + ORIG.encode("utf-8"))
        code, _, err = run(self.dir, ["front", "bom.md", "--set", "title=新しい", "-i"])
        self.assertEqual(code, 0, err)
        self.assertEqual(self.read("bom.md"), b"\xef\xbb\xbf" + SET_TITLE.encode("utf-8"))

    def test_i_with_same_text_does_not_write(self):
        # 値を引用符付きで書いた文書に、同じ値を与える。出力が元と 1 バイトも違わないので書かない
        path = self.put("same.md", ORIG.replace("title: 架空のメモ", 'title: "架空のメモ"').encode("utf-8"))
        before = os.stat(path).st_mtime_ns
        os.utime(path, ns=(before - 10**9, before - 10**9))
        mtime = os.stat(path).st_mtime_ns
        code, _, err = run(self.dir, ["front", "same.md", "--set", "title=架空のメモ", "-i"])
        self.assertEqual(code, 0, err)
        self.assertEqual(os.stat(path).st_mtime_ns, mtime)

    def test_i_keeps_permission_bits(self):
        path = self.put("mode.md", ORIG.encode("utf-8"))
        os.chmod(path, 0o640)
        code, _, err = run(self.dir, ["front", "mode.md", "--set", "title=新しい", "-i"])
        self.assertEqual(code, 0, err)
        self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o640)

    def test_i_on_symlink_keeps_link_and_changes_target(self):
        real = self.put("real.md", ORIG.encode("utf-8"))
        link = os.path.join(self.dir, "link.md")
        os.symlink(real, link)
        code, _, err = run(self.dir, ["front", "link.md", "--set", "title=新しい", "-i"])
        self.assertEqual(code, 0, err)
        self.assertTrue(os.path.islink(link))
        self.assertEqual(self.read("real.md"), SET_TITLE.encode("utf-8"))


class FrontFailures(FrontBase):
    def test_stdin_with_i_is_usage_error(self):
        code, _, _ = run(self.dir, ["front", "-", "--set", "title=x", "-i"], stdin=ORIG.encode("utf-8"))
        self.assertEqual(code, 2)

    def test_stdin_without_i_prints_result(self):
        code, out, err = run(self.dir, ["front", "-", "--set", "title=新しい"],
                             stdin=ORIG.encode("utf-8"))
        self.assertEqual(code, 0, err)
        self.assertEqual(out, SET_TITLE.encode("utf-8"))

    def test_set_without_equal_is_usage_error(self):
        self.put("front.md", ORIG.encode("utf-8"))
        code, _, err = run(self.dir, ["front", "front.md", "--set", "title"])
        self.assertEqual(code, 2)
        self.assertIn("項目=値", err)

    def test_duplicate_key_is_exit_1(self):
        self.put("dup.md", b"---\ntitle: a\ntitle: b\n---\nx\n")
        code, _, err = run(self.dir, ["front", "dup.md", "--set", "title=c"])
        self.assertEqual(code, 1)
        self.assertIn("2 件", err)

    def test_non_utf8_is_exit_1(self):
        self.put("bad.md", "---\ntitle: 見出し\n---\n".encode("shift_jis"))
        code, _, _ = run(self.dir, ["front", "bad.md", "--set", "title=x"])
        self.assertEqual(code, 1)


class Help(unittest.TestCase):
    def test_help_lists_four_commands(self):
        code, out, _ = run(FIX, ["--help"])
        self.assertEqual(code, 0)
        text = out.decode("utf-8")
        for name in ("toc", "view", "show", "front"):
            self.assertIn(name, text)

    def test_usage_error_is_exit_2(self):
        code, _, _ = run(FIX, [])
        self.assertEqual(code, 2)


@unittest.skipUnless(os.path.exists(RUBY), "/usr/bin/ruby が無い")
class FrontRubyReadBack(FrontBase):
    def test_values_read_back_as_same_strings(self):
        values = {"a": "a: b", "b": "#x", "c": '"q" \\ z', "d": "日本語・全角：記号"}
        self.put("v.md", b"x\n")
        args = ["front", "v.md"]
        for k, v in values.items():
            args += ["--set", f"{k}={v}"]
        code, out, err = run(self.dir, args)
        self.assertEqual(code, 0, err)
        # 出力の front matter を ruby が読んで、同じ文字列に戻るか
        text = out.decode("utf-8")
        r = subprocess.run([RUBY, "-e",
                            'require "yaml"; require "json"; $stdin.set_encoding("UTF-8");'
                            ' puts JSON.generate(YAML.load($stdin.read))'],
                           input=text.encode("utf-8"), capture_output=True)
        self.assertEqual(r.returncode, 0, r.stderr.decode("utf-8", "replace"))
        import json
        got = json.loads(r.stdout.decode("utf-8"))
        self.assertEqual({k: got[k] for k in values}, values)


if __name__ == "__main__":
    unittest.main()
