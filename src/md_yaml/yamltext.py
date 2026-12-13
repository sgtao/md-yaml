"""YAML に書くときに危ない文字と、引用符つきの文字列の書き出し。"""
import json
import re


# そのまま書くと YAML が読めないか、別の文字になるもの（制御文字、U+00A0、行区切り、BOM、
# U+FFFE・U+FFFF）。改行とタブは含まない。サロゲートは、書き出すときのエラーのままにする
SPECIAL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u00a0\u2028\u2029\ufeff\ufffe\uffff]")
# LF でない行区切り
BREAKS = re.compile(r"[\r\x85\u2028\u2029]")
# UTF-8 で書けない文字
SURROGATE = re.compile(r"[\ud800-\udfff]")


def quote(s):
    r"""引用符つきの文字列にする。危ない文字だけを \uXXXX の形にし、ほかはそのまま出す。"""
    text = json.dumps(s, ensure_ascii=False)
    return SPECIAL.sub(lambda m: f"\\u{ord(m.group()):04x}", text)


def indent_after_breaks(line, pad):
    """line の中の、LF でない行区切りの後ろにも字下げを足す。"""
    return BREAKS.sub(lambda m: m.group() + pad, line)
