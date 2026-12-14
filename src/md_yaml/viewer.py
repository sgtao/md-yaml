"""view の YAML の書き出しと、show の本文の切り出し。"""
from .document import Doc, UsageFail, content, find
from .yamltext import SPECIAL, quote as q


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
