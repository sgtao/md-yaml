"""view の YAML の書き出し。"""
import json

from .document import SPECIAL, content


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
