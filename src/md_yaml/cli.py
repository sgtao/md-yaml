"""引数、ヘルプ、各コマンド。標準出力と標準エラーに書くのは、ここと output.py だけ。"""
import argparse
import os
import re
import sys

from . import __version__, output
from .document import Fail, UsageFail, decode, find, load, parse, read_bytes, toc_lines
from .frontmatter import _front_print_only, _split_set, apply_sets
from .helptext import DESCRIPTIONS, EXAMPLES, FLOW
from .restore import restore
from .viewer import fixed_level, lossless_yaml, node_yaml, q, scalar_or_block, show, strip_blank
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
    return "\n".join(out) + "\n" if out else ""


def cmd_view(a):
    """front matter と見出しの入れ子を YAML で出す。"""
    if a.lossless and a.fix_levels:
        raise UsageFail("--lossless と --fix-levels は併用できない")
    doc = _open(a.file)
    if a.lossless:
        return lossless_yaml(doc, a.file, a.ids)
    out = [f"file: {q(a.file)}"]
    if a.ids:
        nodes = [find(doc, r) for r in a.ids]
        out.append("sections:" if nodes else "sections: []")
        for node in nodes:
            node_yaml(doc, node, "  ", out, fixed_level(doc, node) if a.fix_levels else None)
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
                node_yaml(doc, node, "  ", out, node.level if a.fix_levels else None)
        else:
            out.append("sections: []")
    return "\n".join(out) + "\n"


def cmd_show(a):
    """節の Markdown を、そのまま出す。"""
    if not a.names and a.until is None:
        raise UsageFail("節か --until を指定する")
    doc = _open(a.file)
    return show(doc, *a.names, until=a.until)


def cmd_front(a):
    """front matter を見る、項目を追加・編集する。-i で書いたときは None を返す。"""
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
        return _front_print_only(lines)
    result = "".join(apply_sets(lines, sets))
    if not a.inplace:
        return result
    if result != "".join(lines):  # 中身が同じなら書かない（更新時刻も変えない）
        output.replace_file(path, (("\ufeff" if bom else "") + result).encode("utf-8"))
    return None


def cmd_restore(a):
    """view --lossless の YAML から Markdown を組み立てる。注意は、書く前に標準エラーに出す。"""
    notes = []
    text = restore(sys.stdin.buffer.read() if a.file == "-" else read_bytes(a.file), a.file, notes)
    for note in notes:
        print(f"md-yaml: 注意: {note}", file=sys.stderr)
    return text


COMMANDS = {
    "toc": "ID 付きの見出し一覧を出す",
    "view": "front matter と見出しの入れ子を YAML で出す（ID で節だけ指定可）",
    "show": "節の Markdown を、そのまま出す",
    "front": "front matter を見る、項目を追加・編集する（-i で書き込む）",
    "restore": "view --lossless の YAML から Markdown に戻す",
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
        p.add_argument("--fix-levels", action="store_true", help="見出しの深さの飛びをつめて、level を親の 1 つ下にする")
        p.add_argument("--lossless", action="store_true", help="restore で元に戻せる形で出す")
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
    return p


def main(argv=None):
    """コマンドを実行して、終了コードを返す。"""
    argv = sys.argv[1:] if argv is None else list(argv)
    if argv and argv[0] in ("--version", "-V"):
        print(f"md-yaml {__version__}")
        return 0
    if not argv or argv[0] not in COMMANDS:
        out = sys.stdout if argv and argv[0] in ("-h", "--help") else sys.stderr
        print(f"使い方: {_prog()} {{toc,view,show,front,restore}} ...", file=out)
        for name, text in COMMANDS.items():
            print(f"  {name:5} {text}", file=out)
        if out is sys.stderr:
            return 2
        print(FLOW.format(p=_call()), end="")
        return 0
    cmd = argv[0]
    a = build_parser(cmd).parse_intermixed_args(argv[1:])
    try:
        output.check(a, a.files if cmd == "toc" else [a.file])
        text = {"toc": cmd_toc, "view": cmd_view, "show": cmd_show, "front": cmd_front,
                "restore": cmd_restore}[cmd](a)
        if text is not None:
            output.emit(a, text)
        return 0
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
