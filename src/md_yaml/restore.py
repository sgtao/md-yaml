"""view --lossless の YAML から Markdown を組み立てる。"""
from .document import Doc, Fail, decode, flat, split_lines
from .viewer import canonical_heading, heading_of
from .yamlread import read
from .yamltext import SURROGATE


def restore(data, name, notes=None):
    """YAML のバイト列を読み、Markdown の文字列を返す。読めない・構成が合わないときは Fail。

    notes に list を渡すと、利用者に知らせる注意を足します。
    """
    notes = [] if notes is None else notes
    y = read("".join(decode(data, name)[1]), name)
    for node in (y, *_every(y.get("sections"))):
        _types(node, name)
    partial = y.get("partial") is True
    if partial:
        whole = [k for k in y if k.startswith("front_matter") or k in ("preamble", "bom")]
        if whole:
            raise Fail(f"{name}: partial（節だけの YAML）には書けない項目: {', '.join(whole)}")
        notes.append(f"{name} は節だけの YAML です。出力は選んだ節だけで、元の文書の全体ではありません")
    nl = "\r\n" if y.get("newline") == "crlf" else "\n"
    ends = {}  # 改行を LF にする行の番号（節だけを出した YAML の、元の末尾の行）
    out = [] if partial else _front(y, name)
    front_lines = len(out)
    out += _lines(y.get("preamble", ""), name)
    want = []
    _nodes(y.get("sections"), 0, out, want, ends, name, notes)
    text = "".join(line + ("\n" if i in ends else nl) for i, line in enumerate(out))
    if not partial and y.get("final_newline") is False:
        text = text[:-len(nl)] if out else text
    if SURROGATE.search(text):
        raise Fail(f"{name}: UTF-8 で書けない文字（対になっていない \\ud800〜\\udfff）がある")
    _verify(text, want, front_lines, partial, name)
    annotated = sum("meta" in node for node in _every(y.get("sections")))
    if annotated:
        notes.append(f"{name} の meta の項目は Markdown に書きません（{annotated} 節）")
    return ("\ufeff" if y.get("bom") is True else "") + text


def _every(nodes):
    """子の節まで含めて、節の dict を順に返す。"""
    for node in nodes if isinstance(nodes, list) else []:
        yield node
        yield from _every(node.get("sections"))


def _types(found, name):
    """印の項目が決まった値でないときは止める（違う値を、黙って読み飛ばさない）。"""
    for key in ("partial", "bom", "final_newline"):
        if key in found and type(found[key]) is not bool:
            raise Fail(f"{name}: {key} は true か false で書く（引用符は付けない）")
    if found.get("newline", "crlf") != "crlf":
        raise Fail(f"{name}: newline は crlf だけ")
    for key in ("front_matter_open", "front_matter_close", "heading"):
        value = found.get(key, "")
        if not isinstance(value, str) or "\n" in value:
            raise Fail(f"{name}: {key} は、改行を含まない引用符つきの文字列で書く")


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


def _nodes(nodes, depth, out, want, ends, name, notes):
    """節を順に行にする。want には、できるはずの見出しの (深さ, 名前, 入れ子の深さ) を足す。"""
    if not isinstance(nodes, list):
        raise Fail(f"{name}: sections がない")
    for node in nodes:
        level, title = node.get("level"), node.get("title")
        if not (type(level) is int and 1 <= level <= 6 and isinstance(title, str)):
            raise Fail(f"{name}: level は引用符なしの 1〜6、title は引用符つきで書く（節: {node.get('id')}）")
        raw = node.get("heading")
        if raw is None or heading_of(raw) != (level, title):
            if raw is not None:  # title・level か heading を直したとき。黙って捨てない
                notes.append(f"見出し行は title と level から作り直しました（heading の {raw} は使いません）")
            raw = canonical_heading(level, title)
        out.append(raw)
        out += _lines(node.get("body", ""), name)
        if node.get("final_newline") is False:
            ends[len(out) - 1] = True
        want.append((level, title, depth))
        _nodes(node.get("sections", []), depth + 1, out, want, ends, name, notes)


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
