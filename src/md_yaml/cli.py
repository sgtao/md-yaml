"""引数、ヘルプ、各コマンド。"""
import argparse
import os
import sys

from .document import Fail, UsageFail, find, load, toc_lines, warn_if_not_md
from .frontmatter import (_front_print_only, _qstr, _read_bytes_text, _set_item,
                          _split_set)
from .viewer import node_yaml, q, scalar_or_block, strip_blank


def cmd_toc(a):
    out = []
    for path in a.files:
        doc = load(path)
        if len(a.files) > 1:
            out.append(path)
        out.extend(toc_lines(doc))
    sys.stdout.buffer.write(("\n".join(out) + "\n" if out else "").encode("utf-8"))
    return 0


def cmd_view(a):
    doc = load(a.file)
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
            out.extend("  " + x for x in doc.fm)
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
    if not a.names and a.until is None:
        print("md-yaml: 節か --until を指定する", file=sys.stderr)
        return 2
    doc = load(a.file)
    pieces = []
    if a.until is not None:
        u = find(doc, a.until)
        pieces.append("".join(doc.lines[:u.start]))
    for ref in a.names:
        node = find(doc, ref)
        pieces.append("".join(doc.lines[node.start:node.end]))
    # 途中の部分が改行で終わらないときだけ、つなぎに改行を 1 つ足す
    text = ""
    for k, piece in enumerate(pieces):
        text += piece
        if k < len(pieces) - 1 and piece and not piece.endswith("\n"):
            text += "\n"
    if text and not text.endswith("\n"):
        text += "\n"
    sys.stdout.buffer.write(text.encode("utf-8"))
    return 0


def cmd_front(a):
    if a.file == "-" and a.inplace:
        raise UsageFail("標準入力（-）には -i を使えない")
    if a.file == "-":
        data = sys.stdin.buffer.read()
        path = "-"
    else:
        path = a.file
        try:
            with open(path, "rb") as f:
                data = f.read()
        except OSError as e:
            raise Fail(f"読めないファイル: {path}（{e.strerror}）")
    warn_if_not_md(path)
    bom, lines = _read_bytes_text(data, path)
    sets = [("set", _split_set(s, "--set")) for s in (a.set or [])]
    sets += [("list", _split_set(s, "--set-list")) for s in (a.set_list or [])]
    if not sets:
        sys.stdout.buffer.write(_front_print_only(lines).encode("utf-8"))
        return 0
    new = lines
    for kind, (key, value) in sets:
        if kind == "set":
            line_text = f"{key}: {_qstr(value)}"
        else:
            items = value.split(",") if value != "" else []
            line_text = f"{key}: [" + ", ".join(_qstr(x) for x in items) + "]"
        new = _set_item(new, key, line_text)
    result = "".join(new)
    if not a.inplace:
        sys.stdout.buffer.write(result.encode("utf-8"))
        return 0
    if result == "".join(lines):
        return 0  # 中身が同じなら書かない（更新時刻も変えない）
    real = os.path.realpath(path)
    mode = os.stat(real).st_mode
    out = (("\ufeff" if bom else "") + result).encode("utf-8")
    tmp = os.path.join(os.path.dirname(real), "." + os.path.basename(real) + ".md-yaml.tmp")
    try:
        with open(tmp, "wb") as f:
            f.write(out)
        os.chmod(tmp, mode & 0o7777)
        os.replace(tmp, real)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    return 0


COMMANDS = {
    "toc": "ID 付きの見出し一覧を出す",
    "view": "front matter と見出しの入れ子を YAML で出す（ID で節だけ指定可）",
    "show": "節の Markdown を、そのまま出す",
    "front": "front matter を見る、項目を追加・編集する（-i で書き込む）",
}


def build_parser(cmd):
    p = argparse.ArgumentParser(prog=f"md-yaml.py {cmd}", description=COMMANDS[cmd])
    if cmd == "toc":
        p.add_argument("files", nargs="+", metavar="FILE")
    elif cmd == "view":
        p.add_argument("file", metavar="FILE")
        p.add_argument("ids", nargs="*", metavar="ID")
    elif cmd == "front":
        p.add_argument("file", metavar="FILE", help="- で標準入力")
        p.add_argument("--set", action="append", metavar="項目=値", help="文字列の項目を追加・更新")
        p.add_argument("--set-list", action="append", metavar="項目=a,b", help="文字列の一覧の項目")
        p.add_argument("-i", dest="inplace", action="store_true", help="ファイルに書き込む")
    else:
        p.add_argument("file", metavar="FILE")
        p.add_argument("names", nargs="*", metavar="節", help="ID か見出し名。指定の順に出る")
        p.add_argument("--until", metavar="節", help="先頭からこの節の手前まで")
    return p


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    if not argv or argv[0] not in COMMANDS:
        out = sys.stdout if argv and argv[0] in ("-h", "--help") else sys.stderr
        print("使い方: md-yaml.py {toc,view,show,front} ...", file=out)
        for name, text in COMMANDS.items():
            print(f"  {name:5} {text}", file=out)
        return 0 if out is sys.stdout else 2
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
    try:
        sys.exit(main())
    except BrokenPipeError:
        # `md-yaml.py toc FILE | head` などで、読む側が先に閉じたとき。黙って終える
        sys.stdout = open(os.devnull, "w")
        sys.exit(0)
