"""front matter の項目の値が、どの行まで続くかを調べる。

値が閉じていない引用符や [ ] { } を持つ間は、行頭から始まる行も値の続きです。
"""
import re


# 行の先頭から値の始まりまで（字下げ、一覧の「- 」、「項目:」、アンカーとタグ）
LEAD = re.compile(
    r"(?P<pad>[ \t]*(?:-[ \t]+)*)"
    r"(?P<key>(?:\"(?:[^\"\\]|\\.)*\"|'(?:[^']|'')*'|[^\s\"'\[\]{}#&!|>][^#]*?):(?:[ \t]+|$))?"
    r"(?:[&!][^ \t]*(?:[ \t]+|$))*")
# 一覧の行（「-k: v」のような項目の行は含まない）
SEQ = re.compile(r"-(?:[ \t]|$)")


class _Scan:
    """値を 1 行ずつ読み、引用符と括弧が閉じたかを覚える。"""

    def __init__(self):
        self.quote = None  # 閉じていない引用符
        self.depth = 0  # 閉じていない [ { の数
        self.start = True  # 次の文字が、値の始まりの位置か
        self.plain = None  # 引用符のない値か | > の塊がある行の字下げ。より深い行は数えない

    @property
    def open(self):
        """引用符か括弧が閉じていない。"""
        return self.quote is not None or self.depth > 0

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
        rest = line[m.end():]
        if rest.startswith(("\"", "'", "[", "{")):
            self.start = True
            self._inside(rest)
        elif rest and not rest.startswith("#"):
            self.plain = len(m.group("pad")) if m.group("key") else indent

    def _inside(self, text):
        """引用符か括弧の中を読む。閉じたら、行の残りは見ない。"""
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
                        if not self.depth:
                            return
            elif c == "#" and (i == 0 or text[i - 1] in " \t"):
                return
            elif c in "\"'" and self.start:
                self.quote = c
            elif c in "[{":
                self.depth += 1
                self.start = True
            elif c in "]}":
                self.depth -= 1
                self.start = False
                if not self.depth:
                    return
            elif c in ",:":
                self.start = True
            elif c not in " \t":
                self.start = False
            i += 1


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
    """lines[i] の項目の値が続く最後の添字と、その間の行頭コメントの添字の list を返す。

    lines は行末の改行を除いた行、close は front matter の閉じの添字です。
    """
    scan = _Scan()
    scan.feed(lines[i])
    last = i
    comments = []
    for j in range(i + 1, close):
        c = lines[j]
        if scan.open:
            if c.startswith("#") and not scan.quote:
                comments.append(j)
        elif not c.strip():
            continue
        elif c.startswith("#"):
            comments.append(j)
            continue
        elif c[0] not in " \t" and not SEQ.match(c):
            break
        scan.feed(c)
        last = j
    if scan.open:
        return _by_indent(lines, i, close), []
    return last, [j for j in comments if j < last]
