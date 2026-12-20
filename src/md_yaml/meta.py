"""view --lossless の YAML の節の項目（meta:）を足す・置き換える・消す・出す。

YAML は作り直さず、該当の行を足し引きするだけにする（手で直した内容を保つ）。
位置は、文字の検索ではなく、yamlread の読み込みで分かった行番号を使う。
"""
from .document import Fail, split_lines
from .yamlread import read
from .yamltext import quote


def _every(nodes):
    """子の節まで含めて、節の dict を順に返す。"""
    for node in nodes if isinstance(nodes, list) else []:
        yield node
        yield from _every(node.get("sections"))


def _pick(doc, ref, name):
    """ID か見出し名（完全一致）で、節を 1 つ選ぶ。"""
    nodes = list(_every(doc.get("sections")))
    hits = [n for n in nodes if n.get("id") == ref] or [n for n in nodes if n.get("title") == ref]
    if not hits:
        raise Fail(f"{name}: 節がない: {ref}")
    if len(hits) > 1:
        ids = ", ".join(str(n.get("id")) for n in hits)
        raise Fail(f"{name}: 同じ名前の節が {len(hits)} 件ある: {ref}（ID で指定する: {ids}）")
    return hits[0]


def _locate(text, ref, name):
    """(行の list, 節の位置 Mark, 節の dict)。"""
    marks = {}
    node = _pick(read(text, name, marks), ref, name)
    return split_lines(text), marks[id(node)], node


def show_items(text, ref, name):
    """節の項目の行を、字下げを外して返す。項目がなければ空。"""
    lines, mark, node = _locate(text, ref, name)
    return "".join(lines[i][mark.indent + 2:] for i in mark.meta_lines.values())


def edit_items(text, ref, sets, unsets, name):
    """YAML の文 text の節 ref の項目を書き換えた文を返す。text に BOM は含めない。

    sets は（項目名, 文字列か文字列の list）の組、unsets は消す項目名。
    """
    lines, mark, node = _locate(text, ref, name)
    if mark.title_end is None:
        raise Fail(f"{name}: title がない節には書けない: {ref}")
    nl = "\r\n" if lines and lines[0].endswith("\r\n") else "\n"
    pad = " " * mark.indent
    items = {key: lines[i] for key, i in mark.meta_lines.items()}
    for key in unsets:
        if key not in items:
            raise Fail(f"{name}: {ref} に項目がない: {key}")
        del items[key]
    for key, value in sets:
        text_value = "[" + ", ".join(quote(x) for x in value) + "]" if isinstance(value, list) else quote(value)
        items[key] = f"{pad}  {key}: {text_value}{nl}"
    block = [f"{pad}meta:{nl}", *items.values()] if items else []
    if mark.meta_end is None:  # meta: がまだないときは、title の行の後ろに作る
        start = end = mark.title_end
    else:
        start, end = mark.meta_start, mark.meta_end
    if block and start and not lines[start - 1].endswith("\n"):
        lines[start - 1] += nl
    lines[start:end] = block
    return "".join(lines)
