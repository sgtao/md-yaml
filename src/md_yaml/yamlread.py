"""view --lossless の形の YAML を読む。ほかの形は、行番号を出して止める。

一般の YAML の読み込みではない。読めるのは、viewer.py の lossless_yaml が書く形だけ。
"""
import json
import re

from .document import Fail
from .frontmatter import KEY_OK

TOP = ("file", "lossless", "partial", "bom", "newline", "final_newline", "front_matter_open",
       "front_matter_close", "front_matter_blank", "front_matter", "preamble", "sections")
NODE = ("id", "level", "title", "heading", "line", "lines", "chars", "final_newline", "body", "sections",
        "meta")
KEY = re.compile(r"([a-z_]+):(?: (.*))?")
AFTER_BREAK = re.compile(r"([\r\x85\u2028\u2029])  ")
WORDS = {"true": True, "false": False, "null": None, "{}": {}, "[]": [], "crlf": "crlf"}


class Mark:
    """節 1 つの、書き換えに要る位置（行の番号は 0 始まり）。"""

    def __init__(self, indent):
        self.indent = indent  # 節の「項目: 値」の字下げ
        self.title_end = None  # title の値の次の行
        self.meta_start = None  # meta: の行
        self.meta_lines = {}  # 項目名 → 行の番号
        self.meta_end = None  # meta の最後の項目の次の行


class Reader:
    """YAML の行を、前から順に読む。"""

    def __init__(self, text, name):
        lines = text.split("\n")
        if lines and not lines[-1]:
            lines.pop()
        if lines and all(x.endswith("\r") for x in lines):  # YAML のファイルが CRLF
            lines = [x[:-1] for x in lines]
        self.lines = lines
        self.at = 0
        self.name = name
        self.marks = {}  # id(節の dict) → Mark

    def fail(self, why):
        """今の行番号を付けて Fail にする。"""
        raise Fail(f"{self.name}:{self.at + 1}: 読めない YAML（{why}）")

    def mapping(self, indent, keys, first=None):
        """字下げ indent の「項目: 値」を、浅くなるまで読む。first は「- 」の後ろの 1 項目目。"""
        found = {}
        pad = " " * indent
        mark = Mark(indent)
        if keys is NODE:
            self.marks[id(found)] = mark
        while first is not None or (self.at < len(self.lines) and self.lines[self.at].startswith(pad)):
            rest = first if first is not None else self.lines[self.at][indent:]
            first = None
            if not rest.strip():
                self.fail("ここに空行は置けない")
            m = KEY.fullmatch(rest)
            if not m:
                self.fail("「項目: 値」の形でない")
            key, value = m.group(1), m.group(2)
            if key not in keys:
                self.fail(f"知らない項目: {key}")
            if key in found:
                self.fail(f"同じ項目が 2 回: {key}")
            if key == "meta":
                if value is not None:
                    self.fail("meta の下に項目を書く（meta: の右には何も書かない）")
                found[key] = self.meta(indent + 2, mark)
                continue
            found[key] = self.value(key, value, indent)
            if key == "title":
                mark.title_end = self.at
        return found

    def meta(self, indent, mark):
        """meta: の下の「項目名: 値」を読む。値は、引用符つきの文字列か、その一覧。"""
        mark.meta_start = self.at
        self.at += 1
        found = {}
        pad = " " * indent
        while self.at < len(self.lines) and self.lines[self.at].startswith(pad):
            key, sep, value = self.lines[self.at][indent:].partition(": ")
            if not sep or not KEY_OK.fullmatch(key):
                self.fail("meta は「項目名: 値」の形で書く")
            if key in found:
                self.fail(f"同じ項目が 2 回: {key}")
            try:
                out = json.loads(value)
            except ValueError:
                out = None
            if not all(isinstance(x, str) for x in (out if isinstance(out, list) else [out])):
                self.fail(f"meta の値は引用符つきの文字列か、その一覧で書く: {key}")
            found[key] = out
            mark.meta_lines[key] = self.at
            self.at += 1
        if not found:
            self.fail("meta の中身がない")
        mark.meta_end = self.at
        return found

    def value(self, key, value, indent):
        """1 項目の値を読み、次の行まで進む。"""
        if value == "|2+":
            self.at += 1
            return self.block(indent + 2)
        if value is None:
            self.at += 1
            if key == "sections":
                return self.items(indent + 2)
            if key == "front_matter":
                return self.front()
            self.fail(f"値がない: {key}")
        if value.startswith('"'):
            try:
                out = json.loads(value)
            except ValueError:
                self.fail("引用符つきの文字列が正しくない")
        elif value in WORDS:
            out = WORDS[value]
        elif value.isdigit():
            out = int(value)
        else:
            self.fail(f"値の形が違う: {key}")
        self.at += 1
        return out

    def block(self, indent):
        """|2+ の塊。空行も含めて、そのまま行にする。"""
        pad = " " * indent
        out = []
        while self.at < len(self.lines):
            line = self.lines[self.at]
            if line.startswith(pad):
                out.append(line[indent:])
            elif not line.strip(" "):
                out.append("")
            else:
                break
            self.at += 1
        return "".join(x + "\n" for x in out)

    def front(self):
        """字下げ 2 の front matter の行を、list にする。"""
        out = []
        while self.at < len(self.lines) and (not self.lines[self.at] or self.lines[self.at].startswith("  ")):
            out.append(AFTER_BREAK.sub(r"\1", self.lines[self.at][2:]))
            self.at += 1
        return out

    def items(self, indent):
        """節の list を読む。"""
        if indent > 2 + 4 * 5:  # 見出しは h6 までなので、入れ子は 6 段まで
            self.fail("sections の入れ子が深すぎる")
        pad = " " * indent + "- "
        out = []
        while self.at < len(self.lines) and self.lines[self.at].startswith(pad):
            out.append(self.mapping(indent + 2, NODE, first=self.lines[self.at][indent + 2:]))
        if not out:
            self.fail("sections の中身がない")
        return out


def read(text, name, marks=None):
    """YAML の文字列を dict にする。読めなければ Fail。marks に dict を渡すと、節の位置（Mark）を足します。"""
    r = Reader(text, name)
    if "lossless: 1" not in r.lines:  # 通常の view の出力は、ここで断る
        raise Fail(f"{name}: view --lossless の出力ではない（lossless: 1 がない）")
    doc = r.mapping(0, TOP)
    if r.at < len(r.lines):
        r.fail("字下げか並びが違う")
    if marks is not None:
        marks.update(r.marks)
    return doc
