"""scripts/install.sh（md-yaml のスキルを入れる・外す・ZIP にする）の検査。

本体を壊さないよう、scripts と skills を一時フォルダに写してから実行する。HOME も一時フォルダにする。
実行：python3 -m unittest discover -s tests
"""
import os
import shutil
import subprocess
import tempfile
import unittest
import zipfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


@unittest.skipUnless(shutil.which("bash"), "bash がない")
class Install(unittest.TestCase):
    def setUp(self):
        self.d = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d)
        self.repo = os.path.join(self.d, "src", "md-yaml")
        for name in ("scripts", "skills"):
            shutil.copytree(os.path.join(ROOT, name), os.path.join(self.repo, name))
        self.home = os.path.join(self.d, "home")
        os.mkdir(self.home)
        self.source = os.path.join(self.repo, "skills", "md-yaml", "SKILL.md")

    def run_sh(self, *args, answer=""):
        env = {k: v for k, v in os.environ.items() if k != "CLAUDE_SKILLS_DIR"}
        env["HOME"] = self.home
        return subprocess.run(["bash", os.path.join(self.repo, "scripts", "install.sh")] + list(args),
                              cwd=self.d, env=env, input=answer, capture_output=True, encoding="utf-8")

    def ok(self, *args, **kw):
        p = self.run_sh(*args, **kw)
        self.assertEqual((p.returncode, p.stderr), (0, ""), p.stdout + p.stderr)
        return p.stdout

    def installed(self, *parts):
        return os.path.join(*parts, "md-yaml", "SKILL.md")

    def test_each_target_in_the_user_scope(self):
        for target, parts in (("claude", (".claude", "skills")), ("agents", (".agents", "skills")),
                              ("codex", (".agents", "skills")), ("copilot", (".copilot", "skills")),
                              ("antigravity", (".gemini", "config", "skills"))):
            with self.subTest(target=target):
                out = self.ok("--target", target, "-y")
                path = self.installed(self.home, *parts)
                self.assertEqual(read(path), read(self.source))
                self.assertIn("入れました: md-yaml", out)
                self.ok("--target", target, "--uninstall", "-y")
                self.assertFalse(os.path.exists(os.path.dirname(path)))

    def test_all_in_a_project_and_only_md_yaml_is_touched(self):
        app = os.path.join(self.d, "app")
        other = os.path.join(app, ".claude", "skills", "other", "SKILL.md")
        write(other, "other")
        write(self.installed(app, ".claude", "skills"), "---\nname: md-yaml\n---\nold\n")
        self.run_sh("--target", "all", "--scope", "project", "--project-dir", app, "-y")
        for base in (".claude", ".agents"):
            self.assertEqual(read(self.installed(app, base, "skills")), read(self.source))
        self.ok("--target", "all", "--scope", "project", "--project-dir", app, "--uninstall", "-y")
        for base in (".claude", ".agents"):
            self.assertFalse(os.path.exists(os.path.join(app, base, "skills", "md-yaml")))
        self.assertEqual(read(other), "other")

    def test_dry_run_and_no_answer_write_nothing(self):
        self.assertIn("dry-run のため、何も変えていません。", self.ok("--dry-run"))
        self.assertIn("中止しました。", self.ok(answer="n\n"))
        self.assertIn("中止しました。", self.ok())
        self.assertEqual(os.listdir(self.home), [])

    def test_a_folder_that_is_not_the_skill_is_never_removed(self):
        # --dir に、clone した md-yaml の親フォルダを指定した場合
        for extra in ((), ("--uninstall",)):
            with self.subTest(extra=extra):
                p = self.run_sh("--dir", os.path.join(self.d, "src"), "-y", *extra)
                self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
                self.assertIn("SKILL.md がない", p.stderr)
                self.assertTrue(os.path.isfile(self.source))
                self.assertTrue(os.path.isfile(os.path.join(self.repo, "scripts", "install.sh")))

    def test_the_source_folder_is_never_removed(self):
        for extra in ((), ("--uninstall",)):
            with self.subTest(extra=extra):
                p = self.run_sh("--dir", os.path.join(self.repo, "skills"), "-y", *extra)
                self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
                self.assertIn("複製元と同じ", p.stderr)
                self.assertTrue(os.path.isfile(self.source))

    def test_a_link_to_the_source_is_replaced_by_a_copy(self):
        dest = os.path.join(self.d, "skills")
        os.mkdir(dest)
        os.symlink(os.path.dirname(self.source), os.path.join(dest, "md-yaml"))
        self.ok("--dir", dest, "-y")
        self.assertFalse(os.path.islink(os.path.join(dest, "md-yaml")))
        self.assertEqual(read(self.installed(dest)), read(self.source))
        self.assertTrue(os.path.isfile(self.source))

    @unittest.skipUnless(shutil.which("zip"), "zip がない")
    def test_zip_has_only_the_skill_folder(self):
        write(os.path.join(self.repo, "skills", "md-yaml", ".DS_Store"), "x")
        self.ok("--zip")
        with zipfile.ZipFile(os.path.join(self.repo, "dist", "md-yaml.zip")) as z:
            self.assertEqual(sorted(z.namelist()), ["md-yaml/", "md-yaml/SKILL.md"])
        self.assertEqual(self.run_sh("--zip", "--target", "claude").returncode, 1)

    def test_help_names_this_repository_only(self):
        out = self.ok("--help")
        self.assertIn("md-yaml", out)
        self.assertNotIn("ced-", out + read(os.path.join(ROOT, "scripts", "install.sh")))


if __name__ == "__main__":
    unittest.main()
