"""文書の読み込み、見出しの解析、節の指定。"""
import os
import re


HEAD = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*?))?(?:[ \t]+#+)?[ \t]*$")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
ID_REF = re.compile(r"h([1-6])@(\d{4})")
# YAML で危ない文字（制御文字・U+00A0・BOM。U+2028・U+2029 は含まない）。
# これを含む文字列は、ASCII でない文字をすべて \uXXXX の形にして書き出す
SPECIAL = re.compile("[\x00-\x08\x0b-\x1f\x7f-\x9f\u00a0\ufeff]")


class MdYamlError(Exception):
    """md-yaml の失敗。ライブラリとして呼んだときは、この型を捕まえる。"""


class Fail(MdYamlError):
    """利用者に理由を伝えて終了コード 1 で止める失敗。"""


class UsageFail(MdYamlError):
    """引数の誤り（終了コード 2）。"""


def content(line):
    """行末の改行（CR・LF）を除いた中身を返す。"""
    return line.rstrip("\r\n")


class Node:
    """見出し 1 つと、その節の範囲。"""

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
        """節の ID（h<深さ>@<通し番号 4 桁>）。"""
        return f"h{self.level}@{self.nid:04d}"


class Doc:
    """読み込んだ文書。行と、front matter と、見出しの木を持つ。"""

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
        """front matter の後から、最初の見出しの手前までの行。"""
        stop = self.nodes[0].start if self.nodes else len(self.lines)
        return self.lines[self.fm_end:stop]


def split_lines(text):
    """文字列を、改行（LF）を残したまま行に分ける。"""
    parts = text.split("\n")
    lines = [p + "\n" for p in parts[:-1]]
    if parts[-1]:
        lines.append(parts[-1])
    return lines


def read_bytes(path):
    """ファイルをバイト列で読む。読めなければ Fail。"""
    try:
        with open(path, "rb") as f:
            return f.read()
    except OSError as e:
        raise Fail(f"読めないファイル: {path}（{e.strerror}）")


def decode(data, path):
    """UTF-8 として読み、(先頭に BOM があったか, 行の list) を返す。BOM は行に含めない。"""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise Fail(f"UTF-8 でないファイル: {path}")
    bom = text.startswith("\ufeff")
    if bom:
        text = text[1:]
    return bom, split_lines(text)


def parse(path, data):
    """読み込んだバイト列を解析して Doc にする。"""
    return Doc(path, decode(data, path)[1])


def load(path):
    """ファイルを読んで Doc を返す。読めない・UTF-8 でないときは MdYamlError。

    拡張子は確かめません（警告はコマンドの側で出します）。
    """
    try:
        path = os.fspath(path)
        data = read_bytes(path)
    except (TypeError, ValueError) as e:
        raise UsageFail(f"ファイル名が使えない: {path!r}（{e}）")
    return parse(path, data)


def flat(nodes):
    """見出しの木を、文書の順に並べる。"""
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
    """toc の出力の行を作る。"""
    out = []
    for node in flat(doc.top):
        pad = "  " * node.depth
        title = f" {node.title}" if node.title else ""
        out.append(f"{pad}{node.id}{title} (L{node.start + 1})")
    return out
