"""view の YAML の書き出し（通常と、元に戻せる形）と、show の本文の切り出し。"""
from .document import HEAD, Doc, UsageFail, content, find
from .yamltext import SPECIAL, indent_after_breaks, quote as q


def scalar_or_block(key, lines, ind, out):
    """本文を YAML に書き足す。危ない文字があれば 1 行の文字列、なければ |2- の塊にする。"""
    text = "\n".join(lines)
    if not text.strip():
        return
    if SPECIAL.search(text):
        out.append(f"{ind}{key}: {q(text)}")
        return
    out.append(f"{ind}{key}: |2-")
    out.extend((ind + "  " + x) if x else "" for x in text.split("\n"))


def strip_blank(lines):
    """行の中身だけにして、前後の空行を除く。"""
    ls = [content(x) for x in lines]
    while ls and not ls[0].strip():
        ls.pop(0)
    while ls and not ls[-1].strip():
        ls.pop()
    return ls


def fixed_level(doc, node):
    """深さの飛びをつめたときの level。最上位の見出しの level に、入れ子の深さを足す。"""
    root = [n for n in doc.top if n.start <= node.start][-1]
    return root.level + node.depth


def node_yaml(doc, node, ind, out, level=None):
    """節 1 つを、子の節まで含めて YAML の行にする。level を渡すと、子は 1 つずつ深くする。"""
    i = ind + "  "
    raw = doc.lines[node.start + 1:node.body_end]
    out.append(f"{ind}- id: {q(node.id)}")
    out.append(f"{i}level: {level or node.level}")
    out.append(f"{i}title: {q(node.title)}")
    out.append(f"{i}line: {node.start + 1}")
    out.append(f"{i}lines: {len(raw)}")
    out.append(f"{i}chars: {sum(len(content(x)) for x in raw)}")
    scalar_or_block("body", strip_blank(raw), i, out)
    if node.kids:
        out.append(f"{i}sections:")
        for kid in node.kids:
            node_yaml(doc, kid, i + "  ", out, level and level + 1)


def newline_of(lines):
    """すべての改行が CRLF なら CRLF、そうでなければ LF（混ざった文書の CR は本文に残す）。"""
    ends = [x for x in lines if x.endswith("\n")]
    return "\r\n" if ends and all(x.endswith("\r\n") for x in ends) else "\n"


def canonical_heading(level, title):
    """名前と深さから作る見出し行。"""
    return "#" * level + (f" {title}" if title else "")


def heading_of(line):
    """見出し行なら (深さ, 名前)、そうでなければ None。"""
    h = HEAD.match(content(line))
    return (len(h.group(1)), h.group(2) or "") if h else None


def keep_block(key, lines, ind, out):
    """行を 1 つも落とさずに書く。|2+ の塊か、危ない文字があれば改行も含む 1 行の文字列。"""
    if not lines:
        return
    text = "".join(x + "\n" for x in lines)
    if SPECIAL.search(text):
        out.append(f"{ind}{key}: {q(text)}")
        return
    out.append(f"{ind}{key}: |2+")
    out.extend((ind + "  " + x) if x else "" for x in lines)


def lossless_yaml(doc, name, refs=()):
    """restore で元に戻せる形の YAML を返す。refs を指定すると、その節だけを出す。"""
    nl = newline_of(doc.lines)
    raw = [x[:-len(nl)] if x.endswith(nl) else x for x in doc.lines]
    unterminated = bool(doc.lines) and not doc.lines[-1].endswith("\n")
    open_end = bool(doc.lines) and not doc.lines[-1].endswith(nl)
    out = [f"file: {q(name)}", "lossless: 1"]
    if refs:
        out.append("partial: true")
    elif doc.bom:
        out.append("bom: true")
    if nl == "\r\n":
        out.append("newline: crlf")
    if not refs:
        if open_end or not doc.lines:
            out.append("final_newline: false")
        _lossless_front(doc, raw, out)
        keep_block("preamble", raw[doc.fm_end:doc.nodes[0].start if doc.nodes else len(raw)], "", out)
    nodes = [find(doc, r) for r in refs] if refs else doc.top
    out.append("sections:" if nodes else "sections: []")
    for node in nodes:
        _lossless_node(doc, node, raw, "  ", out, refs and unterminated)
    return "\n".join(out) + "\n"


def _lossless_front(doc, raw, out):
    """front matter を書く。区切りが --- でないときや、空行だけのときは、その原文も残す。"""
    if doc.fm is None:
        out.append("front_matter: null")
        return
    for key, line in (("front_matter_open", raw[0]), ("front_matter_close", raw[doc.fm_end - 1])):
        if line != "---":
            out.append(f"{key}: {q(line)}")
    body = raw[1:doc.fm_end - 1]
    if not "".join(body).strip():
        if body:
            out.append("front_matter_blank: " + q("".join(x + "\n" for x in body)))
        out.append("front_matter: {}")
        return
    out.append("front_matter:")
    out.extend("  " + indent_after_breaks(x, "  ") for x in body)


def _lossless_node(doc, node, raw, ind, out, mark_end):
    """節 1 つを、子の節まで含めて、見出し行と本文の原文が分かる形で書く。"""
    i = ind + "  "
    lines = doc.lines[node.start + 1:node.body_end]
    out.append(f"{ind}- id: {q(node.id)}")
    out.append(f"{i}level: {node.level}")
    out.append(f"{i}title: {q(node.title)}")
    if raw[node.start] != canonical_heading(node.level, node.title):
        out.append(f"{i}heading: {q(raw[node.start])}")
    out.append(f"{i}line: {node.start + 1}")
    out.append(f"{i}lines: {len(lines)}")
    out.append(f"{i}chars: {sum(len(content(x)) for x in lines)}")
    if mark_end and node.body_end == len(doc.lines):
        out.append(f"{i}final_newline: false")
    keep_block("body", raw[node.start + 1:node.body_end], i, out)
    if node.kids:
        out.append(f"{i}sections:")
        for kid in node.kids:
            _lossless_node(doc, kid, raw, i + "  ", out, mark_end)


def show(doc, *names, until=None):
    """節の Markdown を、そのまま文字列で返す。

    names は ID か見出し名で、指定の順に並べます。until を指定すると、先頭からその節の手前までを
    先に並べます。節も until もないとき、節が見つからないときは MdYamlError。
    """
    if not isinstance(doc, Doc):
        raise UsageFail("doc は load で読んだ文書を渡す")
    if not all(isinstance(r, str) for r in names) or not (until is None or isinstance(until, str)):
        raise UsageFail("節と until は、ID か見出し名の文字列で渡す")
    if not names and until is None:
        raise UsageFail("節か until を指定する")
    pieces = []
    if until is not None:
        u = find(doc, until)
        pieces.append("".join(doc.lines[:u.start]))
    for ref in names:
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
    return text
