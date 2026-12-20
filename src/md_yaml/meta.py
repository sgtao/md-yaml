"""view --lossless の YAML の節に、項目（meta:）を足す・置き換える。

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


def set_items(text, ref, items, name):
    """YAML の文 text の節 ref に、items（項目名と文字列の組）を書いた文を返す。text に BOM は含めない。"""
    marks = {}
    node = _pick(read(text, name, marks), ref, name)
    mark = marks[id(node)]
    if mark.title_end is None:
        raise Fail(f"{name}: title がない節には書けない: {ref}")
    lines = split_lines(text)
    nl = "\r\n" if lines and lines[0].endswith("\r\n") else "\n"
    pad = " " * mark.indent
    found, end = dict(mark.meta_lines), mark.meta_end
    for key, value in items:
        line = f"{pad}  {key}: {quote(value)}{nl}"
        if key in found:
            lines[found[key]] = line
            continue
        if end is None:  # meta: がまだないときは、title の行の後ろに作る
            lines.insert(mark.title_end, f"{pad}meta:{nl}")
            end = mark.title_end + 1
        lines.insert(end, line)
        found[key] = end
        end += 1
    return "".join(lines)
