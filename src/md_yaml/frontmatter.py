"""front matter の追加・更新。指定した項目の行だけを変え、ほかの行は変えない。"""
import re

from .document import Fail, MdYamlError, UsageFail, content, split_lines
from .valuespan import is_item, value_end
from .yamltext import SPECIAL, SURROGATE, quote


KEY_OK = re.compile(r"^[^\s:#'\"\[\]{},&*!|>%@`]+$")


def _check_key(key):
    if not isinstance(key, str) or not KEY_OK.match(key):
        raise UsageFail(f"項目名が使えない: {key!r}")


def _check_library_key(key):
    """set_front の項目名の検査。改行、制御文字、BOM、YAML に書けない文字も断る（--set の検査は変えない）。"""
    _check_key(key)
    if not KEY_OK.fullmatch(key) or SPECIAL.search(key) or SURROGATE.search(key):
        raise UsageFail(f"項目名が使えない: {key!r}")


# YAML が文字列以外（真偽・数・null・日付など）に読む書き方。meta の項目名では使わない
NOT_A_NAME = re.compile(r"(?i)y|n|yes|no|true|false|on|off|null|~|<<|=|[\d+.-].*")


def _check_item(key, value):
    """set の項目名と値（文字列か文字列の list）の検査。front のライブラリの検査に、名前の決まりを足す。"""
    _check_library_key(key)
    if NOT_A_NAME.fullmatch(key):
        raise UsageFail(f"項目名が使えない: {key!r}（YAML が真偽・数・null・日付などと読む名前）")
    if any(SURROGATE.search(x) for x in (value if isinstance(value, list) else [value])):
        raise UsageFail(f"項目 {key} の値は、UTF-8 で書ける文字列で渡す")


def _split_set(raw, flag):
    """コマンドの「項目=値」を、項目と値に分ける。"""
    if "=" not in raw:
        raise UsageFail(f"{flag} は 項目=値 の形で書く: {raw}")
    key, value = raw.split("=", 1)
    _check_key(key)
    return key, value


def _fm_bounds(lines):
    """front matter の（開始の添字、閉じの添字）。なければ None。"""
    if lines and content(lines[0]) == "---":
        for i in range(1, len(lines)):
            if content(lines[i]) in ("---", "..."):
                return 0, i
    return None


def _set_item(lines, key, line_text):
    """front matter の先頭の階層の項目 key を、値の終わりの行まで line_text に置き換える。
    値の中にあった行頭のコメントは、後ろに残す。項目が無ければ front matter の最後に足し、
    front matter が無ければ作る。"""
    nl = "\r\n" if lines and lines[0].endswith("\r\n") else "\n"
    text = line_text + nl
    bounds = _fm_bounds(lines)
    if bounds is None:
        return ["---" + nl, text, "---" + nl] + lines
    start, close = bounds
    pat = re.compile(r"^" + re.escape(key) + r":(?:[ \t]|$)")
    contents = [content(x) for x in lines]
    hits = []
    i = start + 1
    while i < close:
        if not is_item(contents[i]):
            i += 1
            continue
        last, comments = value_end(contents, i, close)
        if pat.match(contents[i]):
            hits.append((i, last, comments))
        i = last + 1
    if len(hits) > 1:
        raise Fail(f"項目 {key} が front matter に {len(hits)} 件ある")
    if not hits:
        return lines[:close] + [text] + lines[close:]
    i, last, comments = hits[0]
    return lines[:i] + [text] + [lines[j] for j in comments] + lines[last + 1:]


def _front_print_only(lines):
    """front matter の中身の行だけをつなげる。front matter がなければ空。"""
    bounds = _fm_bounds(lines)
    if bounds is None:
        return ""
    start, close = bounds
    return "".join(lines[start + 1:close])


def apply_sets(lines, sets):
    """(項目, 値) の並びを順に反映した行の list を返す。値は文字列か、文字列の list。"""
    for key, value in sets:
        if isinstance(value, str):
            line_text = f"{key}: {quote(value)}"
        else:
            line_text = f"{key}: [" + ", ".join(quote(x) for x in value) + "]"
        lines = _set_item(lines, key, line_text)
    return lines


def set_front(text, values=None, lists=None):
    """front matter の項目を追加・更新した本文を返す。

    values は {項目: 文字列}、lists は {項目: 文字列の list} です。values を先に反映します。
    先頭の BOM と改行の種類は保ちます。指定がなければ text をそのまま返します。
    使えない項目名、値の型の誤り、同じ項目が 2 つある front matter は MdYamlError。
    """
    if not isinstance(text, str):
        raise MdYamlError("本文は文字列で渡す")
    for name, arg in (("values", values), ("lists", lists)):
        if arg is not None and not callable(getattr(arg, "items", None)):
            raise UsageFail(f"{name} は dict で渡す")
    sets = []
    for key, value in (values or {}).items():
        _check_library_key(key)
        if not isinstance(value, str) or SURROGATE.search(value):
            raise UsageFail(f"項目 {key} の値は、UTF-8 で書ける文字列で渡す")
        sets.append((key, value))
    for key, items in (lists or {}).items():
        _check_library_key(key)
        if (not isinstance(items, (list, tuple))
                or not all(isinstance(x, str) and not SURROGATE.search(x) for x in items)):
            raise UsageFail(f"項目 {key} の値は、UTF-8 で書ける文字列の list で渡す")
        sets.append((key, list(items)))
    if not sets:
        return text
    bom = text.startswith("\ufeff")
    lines = split_lines(text[1:] if bom else text)
    return ("\ufeff" if bom else "") + "".join(apply_sets(lines, sets))
