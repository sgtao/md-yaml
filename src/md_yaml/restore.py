"""view --lossless の YAML から Markdown を組み立てる。"""
from .document import Doc, Fail, decode, flat, split_lines
from .viewer import canonical_heading, heading_of
from .yamlread import read


def restore(data, name):
    """YAML のバイト列を読み、Markdown の文字列を返す。読めない・構成が合わないときは Fail。"""
    y = read("".join(decode(data, name)[1]), name)
    partial = y.get("partial") is True
    nl = "\r\n" if y.get("newline") == "crlf" else "\n"
    ends = {}  # 改行を LF にする行の番号（節だけを出した YAML の、元の末尾の行）
    out = [] if partial else _front(y, name)
    front_lines = len(out)
    out += _lines(y.get("preamble", ""), name)
    want = []
    _nodes(y.get("sections"), 0, out, want, ends, name)
    text = "".join(line + ("\n" if i in ends else nl) for i, line in enumerate(out))
    if not partial and y.get("final_newline") is False:
        text = text[:-len(nl)] if out else text
    _verify(text, want, front_lines, partial, name)
    return ("\ufeff" if y.get("bom") is True else "") + text


def _lines(value, name):
    """本文の文字列を、行（改行なし）の list にする。"""
    if not isinstance(value, str):
        raise Fail(f"{name}: preamble と body は文字列で書く")
    return [x[:-1] if x.endswith("\n") else x for x in split_lines(value)]


def _front(y, name):
    """front matter の行を作る。front matter がなければ空。"""
    if "front_matter" not in y:
        raise Fail(f"{name}: front_matter がない（ない文書は front_matter: null）")
    fm = y["front_matter"]
    if fm is None:
        return []
    if fm == {}:
        fm = _lines(y.get("front_matter_blank", ""), name)
    elif not isinstance(fm, list):
        raise Fail(f"{name}: front_matter の形が違う")
    return [y.get("front_matter_open", "---"), *fm, y.get("front_matter_close", "---")]


def _nodes(nodes, depth, out, want, ends, name):
    """節を順に行にする。want には、できるはずの見出しの (深さ, 名前, 入れ子の深さ) を足す。"""
    if not isinstance(nodes, list):
        raise Fail(f"{name}: sections がない")
    for node in nodes:
        level, title = node.get("level"), node.get("title")
        if not (type(level) is int and 1 <= level <= 6 and isinstance(title, str)):
            raise Fail(f"{name}: level（1〜6）と title がない節: {node.get('id')}")
        raw = node.get("heading")
        if not (isinstance(raw, str) and heading_of(raw) == (level, title)):
            raw = canonical_heading(level, title)  # title や level を直したときは作り直す
        out.append(raw)
        out += _lines(node.get("body", ""), name)
        if node.get("final_newline") is False:
            ends[len(out) - 1] = True
        want.append((level, title, depth))
        _nodes(node.get("sections", []), depth + 1, out, want, ends, name)


def _verify(text, want, front_lines, partial, name):
    """組み立てた Markdown の見出しと front matter が、YAML のとおりになるかを確かめる。"""
    doc = Doc(name, split_lines(text))
    got = [(n.level, n.title, n.depth) for n in flat(doc.top)]
    if partial:  # 選んだ節だけのときは、節の並びで入れ子が変わるので、深さは比べない
        got, want = [g[:2] for g in got], [w[:2] for w in want]
    elif doc.fm_end != front_lines:
        raise Fail(f"{name}: front matter の範囲が YAML と合わない")
    if got != want:
        raise Fail(f"{name}: 組み立てた見出しが YAML と合わない（本文に見出しを書き足した、"
                   "コードの囲みが閉じていない、入れ子と level が食い違う、など）")
