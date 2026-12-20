"""引数、ヘルプ、各コマンド。標準出力と標準エラーに書くのは、ここと output.py だけ。"""
import os
import sys

from . import __version__, output
from .document import Fail, UsageFail, decode, find, load, parse, read_bytes, toc_lines
from .frontmatter import _check_item, _check_library_key, _front_print_only, _split_set, apply_sets
from .args import COMMANDS, build_parser, call, prog
from .helptext import top_help
from .meta import edit_items, show_items
from .prompttext import prompt_text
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


def _item_args(a):
    """set の引数を、(足す項目の組, 消す項目名) にする。"""
    sets = [_split_set(s, "--set") for s in (a.set or [])]
    for key, value in (_split_set(s, "--set-list") for s in (a.set_list or [])):
        sets.append((key, value.split(",") if value != "" else []))
    for key, value in sets:
        _check_item(key, value)
    names = [key for key, _ in sets]
    for key in dict.fromkeys(names):
        if names.count(key) > 1:
            raise UsageFail(f"同じ項目を --set・--set-list に 2 回指定した: {key}")
    unsets = list(dict.fromkeys(a.unset or []))
    for key in unsets:
        _check_library_key(key)
        if key in dict(sets):
            raise UsageFail(f"同じ項目を、足すと消すの両方に指定した: {key}")
    return sets, unsets


def cmd_set(a):
    """view --lossless の YAML の節の項目を足す・消す・出す。-i で書いたときは None を返す。"""
    if a.file == "-" and a.inplace:
        raise UsageFail("標準入力（-）には -i を使えない")
    if a.append is not None:
        raise UsageFail("set では -a を使えない（YAML の後ろに足すと読めなくなる）")
    if a.inplace and a.out is not None:
        raise UsageFail("-i と -o は併用できない")
    sets, unsets = _item_args(a)
    if a.inplace and not (sets or unsets):
        raise UsageFail("-i は --set・--set-list・--unset と一緒に使う")
    data = sys.stdin.buffer.read() if a.file == "-" else read_bytes(a.file)
    bom, lines = decode(data, a.file)
    if not (sets or unsets):
        shown = show_items("".join(lines), a.section, a.file)
        if not shown:
            print(f"md-yaml: 注意: {a.section} に項目がない", file=sys.stderr)
        return shown
    result = edit_items("".join(lines), a.section, sets, unsets, a.file)
    if not a.inplace:
        return ("\ufeff" if bom else "") + result
    if result != "".join(lines):
        output.replace_file(a.file, (("\ufeff" if bom else "") + result).encode("utf-8"))
    return None


def cmd_restore(a):
    """view --lossless の YAML から Markdown を組み立てる。注意は、書く前に標準エラーに出す。"""
    notes = []
    text = restore(sys.stdin.buffer.read() if a.file == "-" else read_bytes(a.file), a.file, notes)
    for note in notes:
        print(f"md-yaml: 注意: {note}", file=sys.stderr)
    return text


def main(argv=None):
    """コマンドを実行して、終了コードを返す。"""
    argv = sys.argv[1:] if argv is None else list(argv)
    if argv and argv[0] in ("--version", "-V"):
        print(f"md-yaml {__version__}")
        return 0
    if argv and argv[0] == "--prompt":
        print(prompt_text(call()), end="")
        return 0
    if not argv or argv[0] not in COMMANDS:
        helpful = bool(argv) and argv[0] in ("-h", "--help")
        print(top_help(prog(), call()), end="", file=sys.stdout if helpful else sys.stderr)
        return 0 if helpful else 2
    cmd = argv[0]
    a = build_parser(cmd).parse_intermixed_args(argv[1:])
    try:
        output.check(a, a.files if cmd == "toc" else [a.file])
        text = {"toc": cmd_toc, "view": cmd_view, "show": cmd_show, "front": cmd_front,
                "set": cmd_set, "restore": cmd_restore}[cmd](a)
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
