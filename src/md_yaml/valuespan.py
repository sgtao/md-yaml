"""front matter の項目の値が、どの行まで続くかを調べる。

基本は字下げと「-」で決めます。引用符や [ ] { } が閉じていない間と、行頭のコメントの後に
一覧が続くときだけ、その先まで広げます。閉じ方が YAML として正しくないときは広げません
（閉じ忘れを直すときに、後ろの項目を巻き込まないため）。
"""
import re


# 行の先頭から値の始まりまで（字下げ、一覧の「- 」、「項目:」、アンカーとタグ）
LEAD = re.compile(
    r"(?P<pad>[ \t]*(?:-(?:[ \t]+|$))*)"
    r"(?P<key>(?:\"(?:[^\"\\]|\\.)*\"|'(?:[^']|'')*'|[^\s\"'\[\]{}#&!|>][^#]*?):(?:[ \t]+|$))?"
    r"(?:[&!][^ \t]*(?:[ \t]+|$))*")
# 一覧の行（「-k: v」のような項目の行は含まない）
SEQ = re.compile(r"-(?:[ \t]|$)")


class _Scan:
    """値を 1 行ずつ読み、引用符と括弧が閉じたかを覚える。"""

    def __init__(self):
        self.quote = None  # 閉じていない引用符
        self.closers = []  # 閉じていない [ { に対応する閉じ括弧
        self.start = True  # 次の文字が、値の始まりの位置か
        self.colon = False  # [ ] { } の中の今の要素に「: 」があったか
        self.broken = False  # YAML として正しくない閉じ方をした
        self.owner = 0  # 値を持つ項目か「-」の字下げ
        self.plain = None  # 引用符のない値か | > の塊を持つ側の字下げ。より深い行は数えない

    @property
    def open(self):
        """引用符か括弧が閉じていない。"""
        return self.quote is not None or bool(self.closers)

    def feed(self, line):
        """1 行を読む。"""
        if self.open:
            self._inside(line)
            return
        if not line.strip():
            return
        indent = len(line) - len(line.lstrip(" \t"))
        if self.plain is not None and indent > self.plain:
            return
        self.plain = None
        m = LEAD.match(line)
        if m.group("key"):
            self.owner = len(m.group("pad"))
        elif "-" in m.group("pad"):
            self.owner = m.group("pad").rindex("-")
        rest = line[m.end():]
        if rest.startswith(("\"", "'", "[", "{")):
            self.start = True
            self._inside(rest)
        elif rest and not rest.startswith("#"):
            self.plain = self.owner

    def _inside(self, text):
        """引用符か括弧の中を読む。閉じたら、後ろがコメントだけかを確かめて終える。"""
        i = 0
        while i < len(text):
            c = text[i]
            if self.quote:
                if c == "\\" and self.quote == '"':
                    i += 1
                elif c == self.quote:
                    if c == "'" and text[i + 1:i + 2] == "'":
                        i += 1
                    else:
                        self.quote = None
                        self.start = False
                        if not self.closers:
                            return self._closed(text[i + 1:])
            elif c == "#" and (i == 0 or text[i - 1] in " \t"):
                return
            elif c in "\"'" and self.start:
                self.quote = c
            elif c in "!&" and self.start and self.closers:
                while i + 1 < len(text) and text[i + 1] not in " \t,[]{}":
                    i += 1  # タグとアンカーの後ろも、値の始まり
            elif c in "[{":
                self.closers.append("]" if c == "[" else "}")
                self.start, self.colon = True, False
            elif c in "]}":
                if not self.closers or self.closers.pop() != c:
                    self.broken = True
                    return
                self.start = False
                if not self.closers:
                    return self._closed(text[i + 1:])
            elif c == ",":
                self.start, self.colon = True, False
            elif c == ":":
                if text[i + 1:i + 2] in ("", " ", "\t"):
                    self.broken = self.broken or self.colon  # 1 つの要素に「: 」が 2 つ
                    self.colon = True
                self.start = True
            elif c not in " \t":
                self.start = False
            i += 1

    def _closed(self, rest):
        """値を閉じた後の残りを調べる。"""
        tail = rest.lstrip(" \t")
        if tail and not (tail.startswith("#") and tail != rest):  # コメントの # は、前に空白が要る
            self.broken = True


def is_item(line):
    """front matter の先頭の階層の項目の行か。"""
    return bool(line.strip()) and line[0] not in " \t#" and not SEQ.match(line)


def _by_indent(lines, i, close):
    """字下げと「-」だけで決める範囲。値が閉じていない（YAML でない）ときに使う。"""
    last = i
    for j in range(i + 1, close):
        c = lines[j]
        if not c.strip():
            continue
        if c[0] not in " \t" and not SEQ.match(c):
            break
        last = j
    return last


def value_end(lines, i, close):
    """lines[i] の項目の値が続く最後の添字と、置き換えても残すコメントの添字の list を返す。

    lines は行末の改行を除いた行、close は front matter の閉じの添字です。
    """
    base = _by_indent(lines, i, close)
    scan = _Scan()
    last = i
    comments = []
    for j in range(i, close):
        c = lines[j]
        comment = c.lstrip(" \t").startswith("#")
        if scan.open:
            if comment and not scan.quote:
                comments.append(j)
        elif j > i:
            if not c.strip():
                continue
            if comment:
                comments.append(j)
                continue
            if c[0] not in " \t" and not SEQ.match(c):
                break
        scan.feed(c)
        if scan.broken:
            return base, []
        last = j
    if scan.open:
        return base, []
    end = max(last, base)
    return end, [j for j in comments if base < j < end]
