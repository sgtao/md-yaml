"""YAML に書くときに危ない文字と、引用符つきの文字列の書き出し。"""
import json
import re


# そのまま書くと YAML が読めないか、別の文字になるもの（制御文字、U+00A0、行区切り、BOM、
# サロゲート、U+FFFE・U+FFFF）。改行とタブは含まない
SPECIAL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u00a0\u2028\u2029\ud800-\udfff\ufeff\ufffe\uffff]")
# UTF-8 で書けない文字
SURROGATE = re.compile(r"[\ud800-\udfff]")


def quote(s):
    r"""引用符つきの文字列にする。危ない文字だけを \uXXXX の形にし、ほかはそのまま出す。"""
    text = json.dumps(s, ensure_ascii=False)
    return SPECIAL.sub(lambda m: f"\\u{ord(m.group()):04x}", text)
