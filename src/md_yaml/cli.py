"""引数、ヘルプ、各コマンド。標準出力と標準エラーに書くのは、この中だけ。"""
import argparse
import os
import re
import sys

from .document import Fail, UsageFail, decode, find, load, parse, read_bytes, toc_lines
from .frontmatter import _front_print_only, _split_set, apply_sets
from .helptext import DESCRIPTIONS, EXAMPLES, FLOW
from .viewer import node_yaml, q, scalar_or_block, show, strip_blank
from .yamltext import indent_after_breaks


def _warn_if_not_md(path):
    """拡張子が .md でないファイルは、警告だけ出して続ける（標準入力は対象外）。"""
    if path != "-" and not path.lower().endswith(".md"):
        print(f"md-yaml: 警告: {path} は拡張子が .md ではありません。Markdown ではないかもしれません", file=sys.stderr)


def _open(path):
    """コマンド用の読み込み。読めたら拡張子を確かめてから解析する。"""
    data = read_bytes(path)
    _warn_if_not_md(path)
    return parse(path, data)


def cmd_toc(a):
    """ID 付きの見出し一覧を出す。"""
    out = []
    for path in a.files:
        doc = _open(path)
        if len(a.files) > 1:
            out.append(path)
        out.extend(toc_lines(doc))
    sys.stdout.buffer.write(("\n".join(out) + "\n" if out else "").encode("utf-8"))
    return 0


def cmd_view(a):
    """front matter と見出しの入れ子を YAML で出す。"""
    doc = _open(a.file)
    out = [f"file: {q(a.file)}"]
    if a.ids:
        nodes = [find(doc, r) for r in a.ids]
        out.append("sections:" if nodes else "sections: []")
        for node in nodes:
            node_yaml(doc, node, "  ", out)
    else:
        if doc.fm is None:
            out.append("front_matter: null")
        elif not "".join(doc.fm).strip():
            out.append("front_matter: {}")
        else:
            out.append("front_matter:")
            out.extend("  " + indent_after_breaks(x, "  ") for x in doc.fm)
        scalar_or_block("preamble", strip_blank(doc.preamble()), "", out)
        if doc.top:
            out.append("sections:")
            for node in doc.top:
                node_yaml(doc, node, "  ", out)
        else:
            out.append("sections: []")
    sys.stdout.buffer.write(("\n".join(out) + "\n").encode("utf-8"))
    return 0


def cmd_show(a):
    """節の Markdown を、そのまま出す。"""
    if not a.names and a.until is None:
        print("md-yaml: 節か --until を指定する", file=sys.stderr)
        return 2
    doc = _open(a.file)
    sys.stdout.buffer.write(show(doc, *a.names, until=a.until).encode("utf-8"))
    return 0


def cmd_front(a):
    """front matter を見る、項目を追加・編集する。"""
    if a.file == "-" and a.inplace:
        raise UsageFail("標準入力（-）には -i を使えない")
    path = a.file
    data = sys.stdin.buffer.read() if path == "-" else read_bytes(path)
    _warn_if_not_md(path)
    bom, lines = decode(data, path)
    sets = [_split_set(s, "--set") for s in (a.set or [])]
    for key, value in (_split_set(s, "--set-list") for s in (a.set_list or [])):
        sets.append((key, value.split(",") if value != "" else []))
    if not sets:
        sys.stdout.buffer.write(_front_print_only(lines).encode("utf-8"))
        return 0
    result = "".join(apply_sets(lines, sets))
    if not a.inplace:
        sys.stdout.buffer.write(result.encode("utf-8"))
        return 0
    if result == "".join(lines):
        return 0  # 中身が同じなら書かない（更新時刻も変えない）
    _write_atomic(path, (("\ufeff" if bom else "") + result).encode("utf-8"))
    return 0


def _write_atomic(path, out):
    """権限と symlink を保って、同じフォルダの一時ファイル経由で書き換える。"""
    real = os.path.realpath(path)
    mode = os.stat(real).st_mode
    tmp = os.path.join(os.path.dirname(real), "." + os.path.basename(real) + ".md-yaml.tmp")
    try:
        with open(tmp, "wb") as f:
            f.write(out)
        os.chmod(tmp, mode & 0o7777)
        os.replace(tmp, real)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


COMMANDS = {
    "toc": "ID 付きの見出し一覧を出す",
    "view": "front matter と見出しの入れ子を YAML で出す（ID で節だけ指定可）",
    "show": "節の Markdown を、そのまま出す",
    "front": "front matter を見る、項目を追加・編集する（-i で書き込む）",
}


def _prog():
    """使い方の行に出す名前。md-yaml.py で起動したときだけ、その名前にする。"""
    name = os.path.basename(sys.argv[0])
    return name if name == "md-yaml.py" else "md-yaml"


def _call():
    """使用例に書く、起動した呼び方。md-yaml.py は、打ったパスのまま出す。"""
    if _prog() != "md-yaml.py":
        return _prog()
    path = sys.argv[0]
    if re.search(r"[^\w@%+=:,./-]", path, re.ASCII):
        path = "'" + path.replace("'", "'\"'\"'") + "'"
    return f"python3 {path}"


def build_parser(cmd):
    """サブコマンドの引数の定義と、ヘルプを作る。"""
    p = argparse.ArgumentParser(
        prog=f"{_prog()} {cmd}", formatter_class=argparse.RawDescriptionHelpFormatter,
        description=f"{COMMANDS[cmd]}\n\n{DESCRIPTIONS[cmd]}", epilog=EXAMPLES[cmd].format(p=_call()))
    if cmd == "toc":
        p.add_argument("files", nargs="+", metavar="FILE", help="Markdown のファイル")
    elif cmd == "view":
        p.add_argument("file", metavar="FILE", help="Markdown のファイル")
        p.add_argument("ids", nargs="*", metavar="ID", help="ID か見出し名")
    elif cmd == "front":
        p.add_argument("file", metavar="FILE", help="Markdown のファイル（- で標準入力）")
        p.add_argument("--set", action="append", metavar="項目=値", help="文字列の項目を追加・更新。値に空白があるときは引用符で囲みます")
        p.add_argument("--set-list", action="append", metavar="項目=a,b", help="文字列の一覧の項目。要素に , は含められません")
        p.add_argument("-i", dest="inplace", action="store_true", help="ファイルに書き込む")
    else:
        p.add_argument("file", metavar="FILE", help="Markdown のファイル")
        p.add_argument("names", nargs="*", metavar="節", help="ID か見出し名。指定の順に出る")
        p.add_argument("--until", metavar="節", help="先頭からこの節の手前まで")
    return p


def main(argv=None):
    """コマンドを実行して、終了コードを返す。"""
    argv = sys.argv[1:] if argv is None else list(argv)
    if not argv or argv[0] not in COMMANDS:
        out = sys.stdout if argv and argv[0] in ("-h", "--help") else sys.stderr
        print(f"使い方: {_prog()} {{toc,view,show,front}} ...", file=out)
        for name, text in COMMANDS.items():
            print(f"  {name:5} {text}", file=out)
        if out is sys.stderr:
            return 2
        print(FLOW.format(p=_call()), end="")
        return 0
    cmd = argv[0]
    a = build_parser(cmd).parse_intermixed_args(argv[1:])
    a.cmd = cmd
    try:
        if cmd == "toc":
            return cmd_toc(a)
        if cmd == "view":
            return cmd_view(a)
        if cmd == "front":
            return cmd_front(a)
        return cmd_show(a)
    except UsageFail as e:
        print(f"md-yaml: {e}", file=sys.stderr)
        return 2
    except Fail as e:
        print(f"md-yaml: {e}", file=sys.stderr)
        return 1


def run():
    """md-yaml コマンドの入口。"""
    try:
        sys.exit(main())
    except BrokenPipeError:
        # `md-yaml.py toc FILE | head` などで、読む側が先に閉じたとき。黙って終える
        sys.stdout = open(os.devnull, "w")
        sys.exit(0)
