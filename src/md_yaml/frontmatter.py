"""front matter の追加・更新。"""
import json
import re

from .document import SPECIAL, Fail, UsageFail, content


KEY_OK = re.compile(r"^[^\s:#'\"\[\]{},&*!|>%@`]+$")


def _split_set(raw, flag):
    if "=" not in raw:
        raise UsageFail(f"{flag} は 項目=値 の形で書く: {raw}")
    key, value = raw.split("=", 1)
    if not KEY_OK.match(key):
        raise UsageFail(f"項目名が使えない: {key!r}")
    return key, value


def _qstr(s):
    return json.dumps(s, ensure_ascii=bool(SPECIAL.search(s)))


def _read_bytes_text(data, path):
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise Fail(f"UTF-8 でないファイル: {path}")
    bom = text.startswith("\ufeff")
    if bom:
        text = text[1:]
    parts = text.split("\n")
    lines = [p + "\n" for p in parts[:-1]]
    if parts[-1]:
        lines.append(parts[-1])
    return bom, lines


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
    bounds = _fm_bounds(lines)
    if bounds is None:
        return ""
    start, close = bounds
    return "".join(lines[start + 1:close])
