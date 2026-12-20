#!/usr/bin/env python3
"""md-yaml: Markdown の見出し構成を YAML で見て、節を ID か見出し名で抜き出す。

コマンド：toc・view・show・front・restore（使い方は README.md）。
標準ライブラリだけで書く（Python 3.9 以上）。
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), "src"))

from md_yaml.cli import run  # noqa: E402

if __name__ == "__main__":
    run()
