"""--help に出す説明と使用例の文。

字下げ 2 つの行は、そのまま実行できる命令です（# で始まる行は説明）。
{p} は、起動した呼び方に置き換わります。
"""

# 全体の --help の、コマンドの一覧の後に出す
FLOW = """
流れ: 調べる → 抜き出す → 結合する

1. 調べる：見出しと ID を見て、どの節を使うかを決める
  # 見出しの一覧（ID と行番号）
  {p} toc memo.md
  # front matter と本文も、YAML でまとめて見る
  {p} view memo.md

2. 抜き出す：節を ID か見出し名で指定して、そのまま取り出す
  {p} show memo.md 概要

3. 結合する：抜き出した節を、並べて 1 つのファイルにする
  # 同じファイルの節は、指定の順に並ぶ
  {p} show memo.md まとめ 概要 -o joined.md
  # 別のファイルの節は -a で最後に足す（どちらかが失敗すると、終了コードが 0 以外になる）
  {p} show memo.md 概要 -o joined.md && {p} show other.md 補足 -a joined.md

-o と -a は、どのコマンドでも使えます。どちらもなければ標準出力に出します。
-o は、ファイルがすでにあると、上書きするかを聞きます（-y で聞かずに上書き）。
スクリプトの中など端末でないときは、聞かずに書かずに止まります（終了コード 1）。
シェルの > は、出力先に入力と同じファイル名を書くと、中身が消えます。-o と -a は、入力と同じファイルを断ります。

各コマンドの使い方は「{p} <コマンド> --help」で、版は「{p} --version」で見られます。
"""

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
            "節も指定すると、--until の範囲を先に出し、そのあと節を出します。",
    "front": "--set も --set-list もないときは、front matter の中身を出します。\n"
             "指定があるときは、書き換えた後の文書の全体を出します。-i を付けると、ファイルに書き込みます。",
    "restore": "view --lossless の YAML だけから Markdown を作ります。変えていなければ、元と同じバイトになります。\n"
               "通常の view の出力は読めません。本文に見出しを書き足すなど、構成が合わないときは止まります。",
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
  # ファイルに書き込む
  {p} front memo.md --set title=議事録 -i
  # 標準入力から読む
  {p} front - --set title=議事録 < memo.md
""",
    "restore": """使用例:
  # 元に戻せる形で書き出してから、Markdown に戻す
  {p} view memo.md --lossless -o memo.yaml && {p} restore memo.yaml
  # 戻した結果を、別のファイルに書く
  {p} view memo.md --lossless | {p} restore - -o copy.md
""",
}
