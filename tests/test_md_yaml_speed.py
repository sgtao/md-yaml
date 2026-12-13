"""速さ（1 MB の見本で各コマンドが 2 秒以内）と、標準ライブラリだけの import の検査。

見本は、乱数のシードを固定して作る（同じ見本で何度でも再現できる）。架空の本文だけ。
実行：python3 -m unittest discover -s tests
"""
import glob
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "..", "md-yaml.py")
PACKAGE = os.path.join(HERE, "..", "src", "md_yaml")
LIMIT = 2.0
# 標準ライブラリだけ（Python 3.9 の標準の一覧）
STDLIB_OK = {"argparse", "json", "os", "re", "sys"}


def make_sample(path, target_bytes=1_000_000, seed=20261213):
    rnd = random.Random(seed)
    lines = ["---", "title: 大きな見本", "tags: [a]", "---"]
    n = 0
    size = 0
    while size < target_bytes:
        level = rnd.randint(1, 6)
        lines.append("#" * level + f" 節 {n}")
        for _ in range(rnd.randint(1, 4)):
            lines.append("本文の行 " + "あいうえお" * rnd.randint(1, 2))
        lines.append("")
        size = len(("\n".join(lines) + "\n").encode("utf-8"))
        n += 1
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return n


def run(folder, args):
    return subprocess.run([sys.executable, TOOL, *args], cwd=folder,
                          capture_output=True)


class Speed(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.path = os.path.join(self.dir, "big.md")
        make_sample(self.path)
        toc = run(self.dir, ["toc", "big.md"]).stdout.decode("utf-8").splitlines()
        self.a = toc[1].strip().split(" ", 1)[0]
        self.b = toc[199].strip().split(" ", 1)[0]

    def tearDown(self):
        shutil.rmtree(self.dir)

    def _timed(self, args):
        t0 = time.time()
        p = run(self.dir, args)
        dt = time.time() - t0
        self.assertEqual(p.returncode, 0, p.stderr.decode("utf-8", "replace")[:200])
        self.assertLess(dt, LIMIT, f"{args[0]} が {dt:.2f} 秒")

    def test_toc(self):
        self._timed(["toc", "big.md"])

    def test_view(self):
        self._timed(["view", "big.md"])

    def test_view_by_id(self):
        self._timed(["view", "big.md", self.a])

    def test_show(self):
        self._timed(["show", "big.md", self.a, self.b, "--until", self.b])

    def test_front(self):
        self._timed(["front", "big.md", "--set", "title=x"])


class Stdlib(unittest.TestCase):
    def test_only_standard_library_is_imported(self):
        sources = sorted(glob.glob(os.path.join(PACKAGE, "*.py")))
        self.assertTrue(sources, "src/md_yaml に .py がない")
        mods = set()
        for path in [TOOL, *sources]:
            with open(path, encoding="utf-8") as f:
                src = f.read()
            for m in re.finditer(r"^(?:import|from)\s+([A-Za-z_][\w]*)", src, re.M):
                mods.add(m.group(1))
        mods.discard("md_yaml")  # 自分のパッケージ
        self.assertTrue(mods <= STDLIB_OK, f"標準以外の import: {mods - STDLIB_OK}")


if __name__ == "__main__":
    unittest.main()
