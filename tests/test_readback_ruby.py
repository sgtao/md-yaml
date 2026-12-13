"""git 管理下の全 .md で、view の YAML を ruby が読み込め、見出しの数と ID が toc と一致するか。

ruby は /usr/bin/ruby（検査だけに使う）。無ければ飛ばす。
実行：python3 -m unittest discover -s tests
"""
import json
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "..", "md-yaml.py")
REPO = os.path.abspath(os.path.join(HERE, ".."))
RUBY = "/usr/bin/ruby"

READ = (
    'require "yaml"; require "json"; require "date"; $stdin.set_encoding("UTF-8");'
    " d = YAML.load($stdin.read); ids = []; "
    "w = ->(n, dep){ (n||[]).each{|s| ids << [s[\"id\"], dep]; w.(s[\"sections\"], dep + 1)} }; "
    "w.(d[\"sections\"], 0); puts JSON.generate(ids)"
)


def md_files():
    p = subprocess.run(
        ["git", "ls-files", "-co", "--exclude-standard", "-z", "*.md"],
        cwd=REPO, capture_output=True,
    )
    names = [x for x in p.stdout.decode("utf-8", "surrogateescape").split("\0") if x]
    return [n for n in names if os.path.isfile(os.path.join(REPO, n))]


@unittest.skipUnless(os.path.exists(RUBY), "/usr/bin/ruby が無い")
class ReadBackRuby(unittest.TestCase):
    def test_every_git_managed_md_reads_back_with_same_ids(self):
        files = md_files()
        if not files:
            # git のリポジトリの外（コピーなど）では、対象の一覧が取れないので飛ばす
            self.skipTest("git 管理下の .md が取れない（git のリポジトリの外で実行している）")
        bad = []
        for name in files:
            full = os.path.join(REPO, name)
            toc = subprocess.run([sys.executable, TOOL, "toc", full],
                                 capture_output=True)
            view = subprocess.run([sys.executable, TOOL, "view", full],
                                  capture_output=True)
            if toc.returncode != 0 or view.returncode != 0:
                bad.append((name, "md-yaml が失敗: " + view.stderr.decode("utf-8", "replace")[:120]))
                continue
            # toc の行の字下げは入れ子の深さ（2 字で 1 段）。ID と深さの組で比べる
            want = []
            for line in toc.stdout.decode("utf-8").splitlines():
                depth = (len(line) - len(line.lstrip(" "))) // 2
                want.append([line.strip().split(" ", 1)[0], depth])
            r = subprocess.run([RUBY, "-e", READ], input=view.stdout, capture_output=True)
            if r.returncode != 0:
                bad.append((name, "ruby が読めない: " + r.stderr.decode("utf-8", "replace")[:120]))
                continue
            got = json.loads(r.stdout.decode("utf-8"))
            if got != want:
                bad.append((name, f"ID が一致しない（toc {len(want)} 件 / view {len(got)} 件）"))
        self.assertEqual(bad, [], f"{len(files) - len(bad)} / {len(files)} 件が通った。NG: {bad[:5]}")


if __name__ == "__main__":
    unittest.main()
