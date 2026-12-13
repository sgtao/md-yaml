"""front matter の追加・更新。指定した項目の行だけを変え、ほかの行は変えない。"""
import json
import re

from .document import SPECIAL, Fail, MdYamlError, UsageFail, content, split_lines


# YAML に書けない文字（サロゲートと U+FFFE・U+FFFF）
UNWRITABLE = re.compile("[\\ud800-\\udfff\\ufffe\\uffff]")
KEY_OK = re.compile(r"^[^\s:#'\"\[\]{},&*!|>%@`]+$")


def _check_key(key):
    if not isinstance(key, str) or not KEY_OK.match(key):
        raise UsageFail(f"項目名が使えない: {key!r}")


def _check_library_key(key):
    """set_front の項目名の検査。改行、制御文字、BOM、YAML に書けない文字も断る（--set の検査は変えない）。"""
    _check_key(key)
    if not KEY_OK.fullmatch(key) or SPECIAL.search(key) or UNWRITABLE.search(key):
        raise UsageFail(f"項目名が使えない: {key!r}")


def _split_set(raw, flag):
    """コマンドの「項目=値」を、項目と値に分ける。"""
    if "=" not in raw:
        raise UsageFail(f"{flag} は 項目=値 の形で書く: {raw}")
    key, value = raw.split("=", 1)
    _check_key(key)
    return key, value


def _qstr(s):
    return json.dumps(s, ensure_ascii=bool(SPECIAL.search(s)))


def _fm_bounds(lines):
    """front matter の（開始の添字、閉じの添字）。なければ None。"""
    if lines and content(lines[0]) == "---":
        for i in range(1, len(lines)):
            if content(lines[i]) in ("---", "..."):
                return 0, i
    return None


def _set_item(lines, key, line_text):
    """front matter の先頭の階層の項目 key を、line_text に置き換える。
    無ければ front matter の最後に足す。front matter が無ければ作る。"""
    nl = "\r\n" if lines and lines[0].endswith("\r\n") else "\n"
    text = line_text + nl
    bounds = _fm_bounds(lines)
    if bounds is None:
        return ["---" + nl, text, "---" + nl] + lines
    start, close = bounds
    pat = re.compile(r"^" + re.escape(key) + r":(?:[ \t]|$)")
    hits = [i for i in range(start + 1, close) if pat.match(content(lines[i]))]
    if len(hits) > 1:
        raise Fail(f"項目 {key} が front matter に {len(hits)} 件ある")
    if not hits:
        return lines[:close] + [text] + lines[close:]
    i = hits[0]
    last = i
    j = i + 1
    while j < close:
        c = content(lines[j])
        if not c.strip():
            j += 1
            continue
        if c[0] in " \t" or c.startswith("-"):
            last = j
            j += 1
            continue
        break
    return lines[:i] + [text] + lines[last + 1:]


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
            line_text = f"{key}: {_qstr(value)}"
        else:
            line_text = f"{key}: [" + ", ".join(_qstr(x) for x in value) + "]"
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
        if not isinstance(value, str):
            raise UsageFail(f"項目 {key} の値は文字列で渡す")
        sets.append((key, value))
    for key, items in (lists or {}).items():
        _check_library_key(key)
        if not isinstance(items, (list, tuple)) or not all(isinstance(x, str) for x in items):
            raise UsageFail(f"項目 {key} の値は文字列の list で渡す")
        sets.append((key, list(items)))
    if not sets:
        return text
    bom = text.startswith("\ufeff")
    lines = split_lines(text[1:] if bom else text)
    return ("\ufeff" if bom else "") + "".join(apply_sets(lines, sets))
