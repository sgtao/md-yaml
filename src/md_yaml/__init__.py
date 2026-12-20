"""md-yaml: Markdown の見出し構成を見て、節を抜き出し、front matter を書き換える。

ライブラリとして使う名前は、次の 5 つだけです。標準出力と標準エラーには何も書きません。
失敗は MdYamlError になります。

    load(path)                                  文書を読む
    toc(doc)                                    見出しの一覧（行の list）
    show(doc, 節, ..., until=None)              節の Markdown（str）
    set_front(text, values=None, lists=None)    front matter を書き換えた本文（str）
"""
from .document import Doc, MdYamlError, load, toc_lines
from .frontmatter import set_front
from .viewer import show

__version__ = "0.0.4"
__all__ = ["load", "toc", "show", "set_front", "MdYamlError"]


def toc(doc):
    """見出しの一覧を、行の list で返す。1 行は「ID 見出し名 (L行番号)」で、深さは字下げで表す。"""
    if not isinstance(doc, Doc):
        raise MdYamlError("doc は load で読んだ文書を渡す")
    return toc_lines(doc)
