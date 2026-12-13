#!/usr/bin/env python3
"""md-yaml: Markdown の見出し構成を YAML で見て、節を ID か見出し名で抜き出す。

コマンド：toc・view・show・front（使い方は README.md）。
標準ライブラリだけで書く（Python 3.9 以上）。
"""
import argparse
import json
import os
import re
import sys

HEAD = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*?))?(?:[ \t]+#+)?[ \t]*$")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
ID_REF = re.compile(r"h([1-6])@(\d{4})")
# 見出しの中の、YAML で危ない文字（制御文字・行区切り・BOM など）
SPECIAL = re.compile("[\x00-\x08\x0b-\x1f\x7f-\x9f ﻿]")


class Fail(Exception):
    """利用者に理由を伝えて終了コード 1 で止める失敗。"""


class UsageFail(Exception):
    """引数の誤り（終了コード 2）。"""


def content(line):
    return line.rstrip("\r\n")


class Node:
    def __init__(self, nid, level, title, start, depth):
        self.nid = nid
        self.level = level
        self.title = title
        self.start = start  # 見出し行の添字（0 始まり）
        self.depth = depth  # 入れ子の深さ（最上位は 0）
        self.end = None  # この節の範囲の終わり（添字、含まない）
        self.body_end = None  # 直下の文の範囲の終わり（添字、含まない）
        self.kids = []

    @property
    def id(self):
        return f"h{self.level}@{self.nid:04d}"


class Doc:
    def __init__(self, path, lines):
        self.path = path
        self.lines = lines
        self.fm = None  # front matter の中身の行（なければ None）
        self.fm_end = 0  # front matter の終わりの次の添字
        self.top = []
        self.nodes = []  # 見出しの順（ID の通し番号の順）
        self._parse()

    def _parse(self):
        lines = self.lines
        i0 = 0
        if lines and content(lines[0]) == "---":
            for i in range(1, len(lines)):
                if content(lines[i]) in ("---", "..."):
                    self.fm = [content(x) for x in lines[1:i]]
                    self.fm_end = i + 1
                    i0 = i + 1
                    break
        stack = []
        fence = None
        for idx in range(i0, len(lines)):
            c = content(lines[idx])
            if fence:
                m = FENCE.match(c)
                if (m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence)
                        and not c[m.end():].strip()):
                    fence = None
                continue
            m = FENCE.match(c)
            if m:
                fence = m.group(1)
                continue
            h = HEAD.match(c)
            if not h:
                continue
            level = len(h.group(1))
            while stack and stack[-1].level >= level:
                stack.pop()
            node = Node(len(self.nodes) + 1, level, h.group(2) or "", idx, len(stack))
            if stack:
                stack[-1].kids.append(node)
            else:
                self.top.append(node)
            stack.append(node)
            self.nodes.append(node)
        n = len(self.nodes)
        for i, node in enumerate(self.nodes):
            node.body_end = self.nodes[i + 1].start if i + 1 < n else len(lines)
            node.end = len(lines)
            for j in range(i + 1, n):
                if self.nodes[j].level <= node.level:
                    node.end = self.nodes[j].start
                    break

    def preamble(self):
        stop = self.nodes[0].start if self.nodes else len(self.lines)
        return self.lines[self.fm_end:stop]


def warn_if_not_md(path):
    """拡張子が .md でないファイルは、警告だけ出して続ける（標準入力は対象外）。"""
    if path != "-" and not path.lower().endswith(".md"):
        print(f"md-yaml: 警告: {path} は拡張子が .md ではありません。Markdown ではないかもしれません", file=sys.stderr)


def load(path):
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError as e:
        raise Fail(f"読めないファイル: {path}（{e.strerror}）")
    warn_if_not_md(path)
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise Fail(f"UTF-8 でないファイル: {path}")
    if text.startswith("﻿"):
        text = text[1:]
    parts = text.split("\n")
    lines = [p + "\n" for p in parts[:-1]]
    if parts[-1]:
        lines.append(parts[-1])
    return Doc(path, lines)


def flat(nodes):
    for n in nodes:
        yield n
        yield from flat(n.kids)


def find(doc, ref):
    """ID（h2@0003 の形）か見出し名で、節を 1 つ選ぶ。"""
    m = ID_REF.fullmatch(ref)
    if m:
        for node in doc.nodes:
            if node.nid == int(m.group(2)):
                if node.level == int(m.group(1)):
                    return node
                break
        if not any(n.nid == int(m.group(2)) for n in doc.nodes):
            raise Fail(f"節が見つからない: {ref}（この番号の見出しは無い）")
        raise Fail(f"節が見つからない: {ref}（ID の深さが実際の見出しと合わない）")
    hits = [n for n in doc.nodes if n.title == ref]
    if not hits:
        hint = "（節は 1 つのファイルの中で指定する。複数のファイルは受け付けない）" if ref.endswith(".md") else ""
        raise Fail(f"節が見つからない: {ref}{hint}")
    if len(hits) > 1:
        ids = ", ".join(n.id for n in hits)
        raise Fail(f"同じ名前の節が {len(hits)} 件: {ref}（候補: {ids}）。ID で指定する")
    return hits[0]


# ---- toc ----

def toc_lines(doc):
    out = []
    for node in flat(doc.top):
        pad = "  " * node.depth
        title = f" {node.title}" if node.title else ""
        out.append(f"{pad}{node.id}{title} (L{node.start + 1})")
    return out


def cmd_toc(a):
    out = []
    for path in a.files:
        doc = load(path)
        if len(a.files) > 1:
            out.append(path)
        out.extend(toc_lines(doc))
    sys.stdout.buffer.write(("\n".join(out) + "\n" if out else "").encode("utf-8"))
    return 0


# ---- view（YAML） ----

def scalar_or_block(key, lines, ind, out):
    text = "\n".join(lines)
    if not text.strip():
        return
    if SPECIAL.search(text):
        out.append(f"{ind}{key}: {json.dumps(text, ensure_ascii=bool(SPECIAL.search(text)))}")
        return
    out.append(f"{ind}{key}: |2-")
    out.extend((ind + "  " + x) if x else "" for x in text.split("\n"))


def strip_blank(lines):
    ls = [content(x) for x in lines]
    while ls and not ls[0].strip():
        ls.pop(0)
    while ls and not ls[-1].strip():
        ls.pop()
    return ls


def q(s):
    return json.dumps(s, ensure_ascii=bool(SPECIAL.search(s)))


def node_yaml(doc, node, ind, out):
    i = ind + "  "
    raw = doc.lines[node.start + 1:node.body_end]
    out.append(f"{ind}- id: {q(node.id)}")
    out.append(f"{i}level: {node.level}")
    out.append(f"{i}title: {q(node.title)}")
    out.append(f"{i}line: {node.start + 1}")
    out.append(f"{i}lines: {len(raw)}")
    out.append(f"{i}chars: {sum(len(content(x)) for x in raw)}")
    scalar_or_block("body", strip_blank(raw), i, out)
    if node.kids:
        out.append(f"{i}sections:")
        for kid in node.kids:
            node_yaml(doc, kid, i + "  ", out)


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


# ---- show ----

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


# ---- front（front matter の値を変える） ----

KEY_OK = re.compile(r"^[^\s:#'\"\[\]{},&*!|>%@`]+$")


def _split_set(raw, flag):
    if "=" not in raw:
        raise UsageFail(f"{flag} は 項目=値 の形で書く: {raw}")
    key, value = raw.split("=", 1)
    if not KEY_OK.match(key):
        raise UsageFail(f"項目名が使えない: {key!r}")
    return key, value


def _qstr(s):
    return json.dumps(s, ensure_ascii=bool(SPECIAL.search(s)))


def _read_bytes_text(data, path):
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise Fail(f"UTF-8 でないファイル: {path}")
    bom = text.startswith("﻿")
    if bom:
        text = text[1:]
    parts = text.split("\n")
    lines = [p + "\n" for p in parts[:-1]]
    if parts[-1]:
        lines.append(parts[-1])
    return bom, lines


def _fm_bounds(lines):
    """front matter の（開始の添字、閉じの添字）。なければ None。"""
    if lines and content(lines[0]) == "---":
        for i in range(1, len(lines)):
            if content(lines[i]) in ("---", "..."):
                return 0, i
    return None


def _set_item(lines, key, line_text):
    """front matter の先頭の階層の項目 key を、line_text に置き換える。
    無ければ front matter の最後に足す。front matter が無ければ作る。"""
    nl = "\r\n" if lines and lines[0].endswith("\r\n") else "\n"
    text = line_text + nl
    bounds = _fm_bounds(lines)
    if bounds is None:
        return ["---" + nl, text, "---" + nl] + lines
    start, close = bounds
    pat = re.compile(r"^" + re.escape(key) + r":(?:[ \t]|$)")
    hits = [i for i in range(start + 1, close) if pat.match(content(lines[i]))]
    if len(hits) > 1:
        raise Fail(f"項目 {key} が front matter に {len(hits)} 件ある")
    if not hits:
        return lines[:close] + [text] + lines[close:]
    i = hits[0]
    last = i
    j = i + 1
    while j < close:
        c = content(lines[j])
        if not c.strip():
            j += 1
            continue
        if c[0] in " \t" or c.startswith("-"):
            last = j
            j += 1
            continue
        break
    return lines[:i] + [text] + lines[last + 1:]


def _front_print_only(lines):
    bounds = _fm_bounds(lines)
    if bounds is None:
        return ""
    start, close = bounds
    return "".join(lines[start + 1:close])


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
    out = (("﻿" if bom else "") + result).encode("utf-8")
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


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BrokenPipeError:
        # `md-yaml.py toc FILE | head` などで、読む側が先に閉じたとき。黙って終える
        sys.stdout = open(os.devnull, "w")
        sys.exit(0)
