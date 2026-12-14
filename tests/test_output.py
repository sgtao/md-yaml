"""-o・-a・-y の検査。標準出力と同じバイトが書かれ、利用者のファイルを黙って消さないこと。

本文は架空のものだけ。実行：python3 -m unittest discover -s tests
"""
import os
import select
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
import unittest

try:
    import pty
except ImportError:  # Windows
    pty = None

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "..", "md-yaml.py")
MEMO = "---\ntitle: 会議\n---\n# 章\n\n導入\n\n## 概要\n\n目的 🙂\n\n## まとめ\n\n結び"
CTRL_C = b"\x03"
CALLS = [
    ["toc", "memo.md"],
    ["toc", "memo.md", "memo.md"],
    ["view", "memo.md"],
    ["view", "memo.md", "概要"],
    ["show", "memo.md", "まとめ", "概要"],
    ["show", "memo.md", "--until", "概要"],
    ["front", "memo.md"],
    ["front", "memo.md", "--set", "title=次"],
]


class Output(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)
        self.put("memo.md", MEMO.encode("utf-8"))

    def path(self, name):
        return os.path.join(self.dir, name)

    def put(self, name, data):
        with open(self.path(name), "wb") as f:
            f.write(data)

    def get(self, name):
        with open(self.path(name), "rb") as f:
            return f.read()

    def run_tool(self, *args, stdin=b""):
        p = subprocess.run([sys.executable, TOOL, *args], cwd=self.dir, input=stdin, capture_output=True)
        return p.returncode, p.stdout, p.stderr.decode("utf-8")

    def answer(self, reply, *args):
        """端末から答えたときの (終了コード, 端末に出た文)。"""
        master, slave = pty.openpty()
        p = subprocess.Popen([sys.executable, TOOL, *args], cwd=self.dir, stdin=slave,
                             stdout=subprocess.PIPE, stderr=slave)
        os.close(slave)
        shown, limit = b"", time.time() + 20
        while b"[y/N]" not in shown and time.time() < limit and p.poll() is None:
            if select.select([master], [], [], 0.2)[0]:
                shown += os.read(master, 1024)
        if b"[y/N]" in shown and reply == CTRL_C:
            p.send_signal(signal.SIGINT)
        elif b"[y/N]" in shown:
            os.write(master, reply)
        out = p.communicate(timeout=20)[0]
        os.close(master)
        self.assertEqual(out, b"")
        return p.returncode, shown.decode("utf-8")

    def test_same_bytes_as_stdout(self):
        for k, args in enumerate(CALLS):
            with self.subTest(args=args):
                expected = self.run_tool(*args)[1]
                self.assertTrue(expected)
                self.assertEqual(self.run_tool(*args, "-o", f"o{k}"), (0, b"", ""))
                self.assertEqual(self.get(f"o{k}"), expected)
                self.assertEqual(self.run_tool(*args, "-a", f"a{k}"), (0, b"", ""))
                self.assertEqual(self.run_tool(*args, "-a", f"a{k}"), (0, b"", ""))
                first = expected if expected.endswith(b"\n") else expected + b"\n"
                self.assertEqual(self.get(f"a{k}"), first + expected)
                self.assertEqual(self.run_tool(*args, "-o", "-")[1], expected)
                self.assertEqual(self.run_tool(*args, "-a", "-")[1], expected)

    def test_option_position_is_free(self):
        self.assertEqual(self.run_tool("show", "-o", "x", "memo.md", "概要")[0], 0)
        self.assertEqual(self.run_tool("show", "memo.md", "-o", "y", "概要")[0], 0)
        self.assertEqual(self.get("x"), self.get("y"))

    def test_existing_file_is_kept_without_terminal(self):
        self.put("out.md", "大事".encode("utf-8"))
        for stdin in (b"", b"y\n"):
            code, out, err = self.run_tool("show", "memo.md", "概要", "-o", "out.md", stdin=stdin)
            self.assertEqual((code, out), (1, b""))
            self.assertIn("-y", err)
            self.assertEqual(self.get("out.md"), "大事".encode("utf-8"))
        self.assertEqual(self.run_tool("show", "memo.md", "概要", "-o", "out.md", "-y"), (0, b"", ""))
        self.assertEqual(self.get("out.md"), "## 概要\n\n目的 🙂\n\n".encode("utf-8"))

    @unittest.skipUnless(pty, "疑似端末がない")
    def test_confirmation(self):
        new = "## 概要\n\n目的 🙂\n\n".encode("utf-8")
        for reply, yes in ((b"y\n", True), (b"YES\n", True), (b"n\n", False), (b"\n", False),
                           (b"yen\n", False), (b"\x04", False), (CTRL_C, False)):
            with self.subTest(reply=reply):
                self.put("out.md", b"old\n")
                code, shown = self.answer(reply, "show", "memo.md", "概要", "-o", "out.md")
                self.assertIn("out.md", shown)
                self.assertEqual((code, self.get("out.md")), (0, new) if yes else (1, b"old\n"))

    def test_failure_leaves_target_alone(self):
        self.put("out.md", b"old\n")
        for opt in (["-o", "out.md", "-y"], ["-a", "out.md"], ["-o", "new.md"], ["-a", "new.md"]):
            code, out, err = self.run_tool("show", "memo.md", "ない節", *opt)
            self.assertEqual((code, out), (1, b""))
            self.assertIn("節が見つからない", err)
        self.assertEqual(self.get("out.md"), b"old\n")
        self.assertEqual(sorted(os.listdir(self.dir)), ["memo.md", "out.md"])

    def test_input_file_is_refused(self):
        os.symlink("memo.md", self.path("link.md"))
        os.mkdir(self.path("d"))
        for target in ("memo.md", "./memo.md", "d/../memo.md", self.path("memo.md"), "link.md"):
            for opt in (["-o", target], ["-o", target, "-y"], ["-a", target]):
                code, out, err = self.run_tool("show", "memo.md", "概要", *opt)
                self.assertEqual((code, out), (2, b""), opt)
                self.assertIn("入力と同じ", err)
        self.put("b.md", b"# b\n")
        self.assertEqual(self.run_tool("toc", "memo.md", "b.md", "-a", "b.md")[0], 2)
        self.assertEqual(self.get("memo.md"), MEMO.encode("utf-8"))
        self.assertEqual(self.get("b.md"), b"# b\n")

    def test_wrong_combinations(self):
        for args in (["show", "memo.md", "概要", "-o", "x", "-a", "y"],
                     ["show", "memo.md", "概要", "-y"],
                     ["show", "memo.md", "概要", "-a", "x", "-y"],
                     ["front", "memo.md", "--set", "a=b", "-i", "-o", "x"],
                     ["front", "memo.md", "--set", "a=b", "-i", "-a", "x"],
                     ["show", "memo.md", "概要", "-o", ""]):
            code, out, err = self.run_tool(*args)
            self.assertEqual((code, out), (2, b""), args)
            self.assertIn("md-yaml: ", err)
            self.assertNotIn("Traceback", err)
        self.assertEqual(os.listdir(self.dir), ["memo.md"])

    def test_append_adds_a_newline_only_when_needed(self):
        new = "## 概要\n\n目的 🙂\n\n".encode("utf-8")
        for before, after in ((b"", new), (b"a", b"a\n" + new), (b"a\n", b"a\n" + new), (b"a\r\n", b"a\r\n" + new)):
            self.put("out.md", before)
            self.assertEqual(self.run_tool("show", "memo.md", "概要", "-a", "out.md"), (0, b"", ""))
            self.assertEqual(self.get("out.md"), after)
        self.put("none.md", "見出しなし\n".encode("utf-8"))
        self.put("out.md", b"a")
        self.assertEqual(self.run_tool("toc", "none.md", "-a", "out.md"), (0, b"", ""))
        self.assertEqual(self.get("out.md"), b"a")

    def test_symlink_and_mode_are_kept(self):
        self.put("real.md", b"old\n")
        os.chmod(self.path("real.md"), 0o640)
        os.symlink("real.md", self.path("link.md"))
        self.assertEqual(self.run_tool("show", "memo.md", "概要", "-o", "link.md", "-y")[0], 0)
        self.assertTrue(os.path.islink(self.path("link.md")))
        self.assertIn("目的".encode("utf-8"), self.get("real.md"))
        self.assertEqual(stat.S_IMODE(os.stat(self.path("real.md")).st_mode), 0o640)

    def test_unwritable_targets_give_a_reason(self):
        os.mkdir(self.path("d"))
        self.put("ro.md", b"old\n")
        os.chmod(self.path("ro.md"), 0o444)
        targets = ["d", "ない/x.md"] + (["ro.md"] if os.getuid() else [])
        for target in targets:
            for opt in (["-o", target, "-y"], ["-a", target]):
                code, out, err = self.run_tool("show", "memo.md", "概要", *opt)
                self.assertEqual((code, out), (1, b""), opt)
                self.assertTrue(err.startswith("md-yaml: 書けない"), err)
        self.assertEqual(self.get("ro.md"), b"old\n")

    def test_device_is_written_directly(self):
        before = os.stat(os.devnull).st_mode
        self.assertEqual(self.run_tool("show", "memo.md", "概要", "-o", os.devnull), (0, b"", ""))
        self.assertEqual(os.stat(os.devnull).st_mode, before)

    def test_stdin_input(self):
        code, _, err = self.run_tool("front", "-", "--set", "title=x", "-o", "out.md", stdin=b"# a\n")
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(self.get("out.md"), b'---\ntitle: "x"\n---\n# a\n')


if __name__ == "__main__":
    unittest.main()
