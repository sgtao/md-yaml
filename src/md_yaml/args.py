"""引数の定義と、ヘルプに出す呼び方。cli.py から分けてある（cli.py を 200 行以内に保つため）。"""
import argparse
import os
import re
import sys

from . import output
from .helptext import DESCRIPTIONS, EXAMPLES

COMMANDS = {
    "toc": "ID 付きの見出し一覧を出す",
    "view": "front matter と見出しの入れ子を YAML で出す（ID で節だけ指定可）",
    "show": "節の Markdown を、そのまま出す",
    "front": "front matter を見る、項目を追加・編集する（-i で書き込む）",
    "set": "view --lossless の YAML の節の項目を足す・消す・出す（-i で書き込む）",
    "restore": "view --lossless の YAML から Markdown に戻す",
}


def prog():
    """使い方の行に出す名前。md-yaml.py で起動したときだけ、その名前にする。"""
    name = os.path.basename(sys.argv[0])
    return name if name == "md-yaml.py" else "md-yaml"


def call():
    """使用例に書く、起動した呼び方。md-yaml.py は、打ったパスのまま出す。"""
    if prog() != "md-yaml.py":
        return prog()
    path = sys.argv[0]
    if re.search(r"[^\w@%+=:,./-]", path, re.ASCII):
        path = "'" + path.replace("'", "'\"'\"'") + "'"
    return f"python3 {path}"


def build_parser(cmd):
    """サブコマンドの引数の定義と、ヘルプを作る。"""
    p = argparse.ArgumentParser(
        prog=f"{prog()} {cmd}", formatter_class=argparse.RawDescriptionHelpFormatter,
        description=f"{COMMANDS[cmd]}\n\n{DESCRIPTIONS[cmd]}", epilog=EXAMPLES[cmd].format(p=call()))
    if cmd == "toc":
        p.add_argument("files", nargs="+", metavar="FILE", help="Markdown のファイル")
    elif cmd == "view":
        p.add_argument("file", metavar="FILE", help="Markdown のファイル")
        p.add_argument("ids", nargs="*", metavar="ID", help="ID か見出し名")
        p.add_argument("--fix-levels", action="store_true", help="見出しの深さの飛びをつめて、level を親の 1 つ下にする")
        p.add_argument("--lossless", action="store_true", help="restore で元に戻せる形で出す")
    elif cmd == "set":
        p.add_argument("file", metavar="FILE", help="view --lossless で作った YAML（- で標準入力）")
        p.add_argument("section", metavar="節", help="ID か見出し名（完全一致）")
        p.add_argument("--set", action="append", metavar="項目=値", help="文字列の項目を追加・更新")
        p.add_argument("--set-list", action="append", metavar="項目=a,b", help="文字列の一覧の項目。要素に , は含められません")
        p.add_argument("--unset", action="append", metavar="項目", help="項目を消す")
        p.add_argument("-i", dest="inplace", action="store_true", help="ファイルに書き込む")
    elif cmd == "restore":
        p.add_argument("file", metavar="FILE", help="view --lossless で作った YAML（- で標準入力）")
    elif cmd == "front":
        p.add_argument("file", metavar="FILE", help="Markdown のファイル（- で標準入力）")
        p.add_argument("--set", action="append", metavar="項目=値", help="文字列の項目を追加・更新。値に空白があるときは引用符で囲みます")
        p.add_argument("--set-list", action="append", metavar="項目=a,b", help="文字列の一覧の項目。要素に , は含められません")
        p.add_argument("-i", dest="inplace", action="store_true", help="ファイルに書き込む")
    else:
        p.add_argument("file", metavar="FILE", help="Markdown のファイル")
        p.add_argument("names", nargs="*", metavar="節", help="ID か見出し名。指定の順に出る")
        p.add_argument("--until", metavar="節", help="先頭からこの節の手前まで")
    output.add_options(p)
    if cmd == "set":  # -a は cmd_set が理由を出して断る。使えないものは --help に出さない
        next(x for x in p._actions if x.dest == "append").help = argparse.SUPPRESS
    return p
