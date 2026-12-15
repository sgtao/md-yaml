"""view --fix-levels と --version の検査。

本文は架空のものだけ。実行：python3 -m unittest discover -s tests
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
TOOL = os.path.join(ROOT, "md-yaml.py")


def run(*args):
    p = subprocess.run([sys.executable, TOOL, *args], capture_output=True)
    return p.returncode, p.stdout.decode("utf-8"), p.stderr.decode("utf-8")


class FixLevels(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)

    def doc(self, levels):
        path = os.path.join(self.dir, "a.md")
        with open(path, "w", encoding="utf-8") as f:
            f.write("".join(f"{'#' * n} 見出し{k}\n\nlevel: 9\n\n" for k, n in enumerate(levels)))
        return path

    def levels(self, *args):
        code, out, err = run("view", *args)
        self.assertEqual((code, err), (0, ""))
        return [int(x) for x in re.findall(r"^ +level: (\d)$(?=\n +title)", out, re.M)]

    def test_levels_are_packed(self):
        for before, after in (
            ([1, 2, 6], [1, 2, 3]),
            ([1, 2, 6, 3, 2], [1, 2, 3, 3, 2]),
            ([1, 3, 4, 6, 2], [1, 2, 3, 4, 2]),
            ([1, 4, 3, 2], [1, 2, 2, 2]),
            ([6, 6, 1, 3], [6, 6, 1, 2]),
            ([2, 4, 1, 5, 6], [2, 3, 1, 2, 3]),
            ([1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 6]),
        ):
            with self.subTest(before=before):
                path = self.doc(before)
                self.assertEqual(self.levels(path), before)
                self.assertEqual(self.levels(path, "--fix-levels"), after)

    def test_only_level_lines_change(self):
        path = self.doc([1, 3, 6, 2, 5])
        a = run("view", path)[1].split("\n")
        b = run("view", path, "--fix-levels")[1].split("\n")
        self.assertEqual(len(a), len(b))
        changed = [(x, y) for x, y in zip(a, b) if x != y]
        self.assertEqual(len(changed), 3)
        for x, y in changed:
            self.assertEqual(re.sub(r"\d$", "", x), re.sub(r"\d$", "", y))
            self.assertRegex(x, r"^ +level: \d$")

    def test_chosen_section_has_the_same_level_as_in_the_whole(self):
        path = self.doc([1, 2, 6, 1, 4, 6])
        self.assertEqual(self.levels(path, "h6@0003", "--fix-levels"), [3])
        self.assertEqual(self.levels(path, "--fix-levels", "見出し4", "見出し1"), [2, 3, 2, 3])

    def test_each_section_alone_matches_the_whole(self):
        for before in ([2, 4, 1, 5, 6], [6, 6, 1, 3], [3, 5, 2, 6], [1, 2, 6, 1, 4, 6]):
            path = self.doc(before)
            whole = self.levels(path, "--fix-levels")
            for k in range(len(before)):
                with self.subTest(before=before, k=k):
                    self.assertEqual(self.levels(path, f"見出し{k}", "--fix-levels")[0], whole[k])

    def test_other_commands_do_not_take_it(self):
        self.assertEqual(run("toc", self.doc([1]), "--fix-levels")[0], 2)


class Version(unittest.TestCase):
    def test_versions_agree(self):
        with open(os.path.join(ROOT, "pyproject.toml"), encoding="utf-8") as f:
            version = re.search(r'^version = "(.+)"$', f.read(), re.M).group(1)
        with open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8") as f:
            self.assertEqual(re.search(r"^## (\S+)", f.read(), re.M).group(1), version)
        for flag in ("--version", "-V"):
            self.assertEqual(run(flag), (0, f"md-yaml {version}\n", ""))
        self.assertIn("--version", run("--help")[1])


if __name__ == "__main__":
    unittest.main()
