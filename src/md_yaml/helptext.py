"""--help に出す説明と使用例の文。

字下げ 2 つの行は、そのまま実行できる命令です（# で始まる行は説明）。
{p} は、起動した呼び方に置き換わります。
"""

# 全体の --help（コマンドの一覧と、ほかの案内だけ）。手順は --prompt に出す
TOP = """使い方: {prog} {toc,view,show,front,set,restore} ...
Markdown の見出しを調べ、節を原文のまま抜き出して結合します。
  toc      ID 付きの見出し一覧を出す
  view     front matter と見出しの入れ子を YAML で出す
  show     節の Markdown を、そのまま出す
  front    front matter を見る、書き換える（-i で書き込む）
  set      view --lossless の YAML の節の項目（summary など）を足す・消す
  restore  view --lossless の YAML から Markdown に戻す

共通のオプション: -o FILE（FILE に書く）、-a FILE（FILE の最後に足す）、
                  -y（-o の出力先を聞かずに上書きする。作り直してよいファイルだけ）

{p} --prompt   LLM 向けの使い方（手順と注意）
{p} --version  版を出す
各コマンドの使い方は「{p} <コマンド> --help」で見る
"""


def top_help(prog, call):
    """全体の --help の文。prog は起動名、call は起動した呼び方。"""
    return TOP.replace("{prog}", prog).replace("{p}", call)


# 各コマンドの --help の、引数の説明の前に出す
DESCRIPTIONS = {
    "toc": "見出しを 1 行ずつ「ID 見出し名 (L行番号)」で出します。深さは字下げで表します。\n"
           "ID は h<深さ>@<4 桁> の形で、ファイルの先頭からの見出しの順です。\n"
           "ファイルを直すと ID は変わるので、抜き出す前に確かめます。\n"
           "見出しは # 〜 ###### の行です。下線の見出し（Setext 形式）は対象外です。",
    "view": "ID を指定しなければ文書の全体を、指定すればその節（子の節を含む）だけを出します。\n"
            "ID は toc で調べる h<深さ>@<4 桁> の形です。ID の代わりに見出し名も書けます。\n"
            "--fix-levels は、h1 の下の h3 のような深さの飛びをつめて、level を親の 1 つ下にします。\n"
            "最上位の見出しの level と、id（元の Markdown の見出しを指す）は変えません。",
    "show": "節は ID（h<深さ>@<4 桁>）か、見出し名の完全一致で指定します。\n"
            "節の範囲は、子の節までを含みます。いくつでも指定でき、指定の順に出ます。\n"
            "空白を含む見出し名は、引用符で囲みます。\n"
            "--until は、先頭からその節の手前までです（front matter を含みます）。\n"
            "節も指定すると、--until の範囲を先に出し、そのあと節を出します。\n"
            "出力は必ず改行で終わります。節の末尾の空行や区切り線も含みます（--until の範囲も同じ）。\n"
            "結果は > ではなく -o・-a で書きます。> で入力と同じファイルを指定すると、中身が消えます。",
    "front": "--set も --set-list もないときは、front matter の中身を出します。\n"
             "指定があるときは、書き換えた後の文書の全体を出します。-i を付けると、ファイルに書き込みます。\n"
             "扱えるのは文字列と文字列の一覧だけです。書き換える項目の行にあるコメントは消えます。\n"
             "利用者のファイルに初めて -i で書くときは、先に写しで試します。",
    "set": "節の下の meta: の項目を足す・消す・出します。同じ名前があれば置き換えます。ほかの行は変えません。\n"
           "--set・--set-list・--unset がないときは、その節の項目を出します。\n"
           "-i を付けなければ、ファイルは変えずに、書き換えた YAML の全体を出します。\n"
           "項目名に空白、: # と引用符は使えません。値は文字列か文字列の一覧です。空白を含む値は引用符で囲みます。\n"
           "要約やキーワードの中身は md-yaml は作りません。使う側が書いて渡します。\n"
           "restore は meta を使いません。元の文書を直して view し直すと、項目は引き継がれません。",
    "restore": "view --lossless の YAML だけから Markdown を作ります。変えていなければ、元と同じバイトになります。\n"
               "通常の view の出力は読めません。本文に見出しを書き足すなど、構成が合わないときは止まります。\n"
               "set で足した meta: の項目は使いません（使わなかった節の数を標準エラーに出します）。\n"
               "直すのは body: |2+ の下の行（同じ字下げのまま）、title、level です。heading と |2+ の行は変えません。\n"
               "level を変えるときは、入れ子（sections の位置）も合わせます。\n"
               "節を消すには - id: の行から、字下げが同じか浅い次の行の手前まで（子の節も消えます）。\n"
               "sections: の下が空になれば sections: の行も消します。足すには level・title・body の項目を並べます。\n"
               "戻し先に元のファイルを指定せず、別の名前に書いて、違いを確かめてから置き換えます。\n"
               "節を指定して出した YAML を元の文書に上書きすると、ほかの内容がなくなります。",
}

# 各コマンドの --help の、最後に出す
EXAMPLES = {
    "toc": """使用例:
  # 1 つのファイルの見出しを調べる
  {p} toc memo.md
  # 複数のファイルをまとめて調べる（ファイル名の行で区切る）
  {p} toc memo.md other.md
  # ファイルに書く
  {p} toc memo.md -o memo-toc.txt
""",
    "view": """使用例:
  # 文書の全体
  {p} view memo.md
  # ID で節を 1 つ
  {p} view memo.md h2@0002
  # 見出し名でも指定できる
  {p} view memo.md 手順
  # 節の深さの飛びをつめて出す
  {p} view memo.md 概要 --fix-levels
  # 見出しの深さの飛びをつめて、YAML ファイルに書く
  {p} view memo.md --fix-levels -o memo.yaml
  # restore で元に戻せる形で出す
  {p} view memo.md --lossless
""",
    "show": """使用例:
  # 見出し名で 1 つの節
  {p} show memo.md 概要
  # ID と見出し名を混ぜて、指定の順に
  {p} show memo.md h2@0004 手順
  # 空白を含む見出し名は、引用符で囲む
  {p} show memo.md "準備 と 確認"
  # 先頭から「手順」の手前まで
  {p} show memo.md --until 手順
  # 新しいファイルに書く
  {p} show memo.md 概要 -o joined.md
  # ファイルの最後に足す（なければ新しく作る）
  {p} show memo.md まとめ -a joined.md
""",
    "front": """使用例:
  # front matter を見る
  {p} front memo.md
  # 書き換えた結果を確かめる（ファイルは変わらない）
  {p} front memo.md --set title=議事録 --set-list tags=会議,記録
  # 書き換えた結果を、別のファイルに書く
  {p} front memo.md --set title=議事録 -o new.md
  # 写しに書き込んで試す
  cp memo.md memo-copy.md && {p} front memo-copy.md --set title=議事録 -i
  # ファイルに書き込む
  {p} front memo.md --set title=議事録 -i
  # 標準入力から読む
  {p} front - --set title=議事録 < memo.md
""",
    "set": """使用例:
  # 書き換えた YAML を確かめる（ファイルは変わらない）
  {p} view memo.md --lossless -o memo.yaml && {p} set memo.yaml 概要 --set summary=要約
  # キーワードの一覧を書き込む
  {p} view memo.md --lossless -o m.yaml && {p} set m.yaml 概要 --set-list keywords=会議,予定 -i
  # 節の項目を見る
  {p} view memo.md --lossless | {p} set - 概要 --set owner=佐藤 | {p} set - 概要
  # 項目を消す
  {p} view memo.md --lossless | {p} set - 概要 --set a=1 | {p} set - 概要 --unset a
""",
    "restore": """使用例:
  # 元に戻せる形で書き出してから、Markdown に戻す
  {p} view memo.md --lossless -o memo.yaml && {p} restore memo.yaml
  # 戻した結果を、別のファイルに書く
  {p} view memo.md --lossless | {p} restore - -o copy.md
""",
}
