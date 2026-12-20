"""md-yaml --prompt に出す、LLM 向けの使い方。{p} は起動した呼び方に置き換える。

SKILL.md は、この文を読むように指示する。手順の詳しい説明はここに置く。
"""

PROMPT = """md-yaml の使い方（LLM 向け）。使う前に読む。

## 始める
1. {p} --version で版を確かめる。0.0.5 より古い、または --prompt がないときは、
   uv tool upgrade md-yaml を利用者に示し、上げてよいかを聞く。断られたら、入っている版で続ける。
2. 使うコマンドは、初めて使う前に {p} <コマンド> --help を読む（toc・view・show・front・restore）。

## 手順
1. 調べる：{p} toc FILE で見出しと ID を見る（ファイルは複数渡せる）。出力は「ID 見出し名 (L行番号)」で、
   深さは字下げで表す。ID は文書を直すと変わる。
2. 抜き出す：{p} show FILE 節 で、ID か見出し名（完全一致）を指定する。空白を含む名前は引用符で囲む。
   --until 節 は、先頭から節の手前まで。親と子の節を両方指定すると、子の節は 2 回出る。
3. 結合する：最初の部分は -o、続きは -a で書く。区切り線（---）や空行は自動で入らないので、
   要るときだけ printf で足す。set -eu を付けて、途中で止まるようにする。つなぎ目の空行を確かめる。
4. 確かめる：できたファイルを {p} toc で見て、頼まれた節が頼まれた順にあるかを確かめてから報告する。
5. front matter：{p} front FILE で見る。--set・--set-list で書き換えた結果を先に見る。-i は写しで試してから書く。
6. YAML で直す：{p} view FILE --lossless -o FILE.yaml で出し、YAML を直して、
   {p} restore FILE.yaml -o 別の名前.md で戻す。戻したら toc で確かめる。
7. 見る：{p} view FILE で front matter と見出しの入れ子を YAML で見る（--fix-levels で深さの飛びをつめる）。

## 気をつけること
- 利用者のファイルに書く前に、上書きしてよいかを確かめる。-y は、作り直してよい出力先だけに付ける。
  止まったからといって -y を足さず、利用者に確かめる。
- -o・-a の出力先が入力と同じファイルなら断られる。シェルの > は、出力先に入力と同じファイル名を書くと、中身が消えます。
- 出力先のフォルダは作られない（必要なら mkdir -p で作る）。
- restore の戻し先に元のファイルを指定しない。元の内容が置き換わるので、別の名前に書いて違いを確かめる。
- 見出しとして扱うのは # 〜 ###### の行だけ。下線の見出し（Setext 形式）は対象外。
- 改行コードは元のまま。CRLF と LF の文書をつなぐと、混ざる。
- 拡張子が .md でないファイルは、警告を出して続ける。
- 本文は要約・書き直しをせず、原文のまま抜き出す。
- front は文字列と文字列の一覧だけ扱う。書き換える項目の行にあるコメントは消える。

## YAML の直し方（restore）
- 本文は body: |2+ の下の行を、同じ字下げのまま直す。塊の末尾の空行も本文の一部。
- 見出しの名前は title、深さは level を直す。heading は直さない。合わなくなると ## 名前 の形で作り直し、注意を出す。
- 節を消すには、その - id: から次の節の手前までを消す。足すには level・title・body を持つ項目を sections に並べる。
- 本文に # の見出し行を書き足さない。summary など新しい項目は足せない（理由と行番号を出して止まる）。

## 終了コード
0 は成功、1 は失敗（ない節、同じ名前の節、出力先がすでにある、など）、2 は引数の誤り。理由は標準エラーに出る。

## 例（見本の memo.md と other.md で、そのまま実行できる）
  {p} toc memo.md
  {p} show memo.md 概要
  {p} show memo.md --until 手順 -o joined.md -y
  {p} show memo.md まとめ -a joined.md
  {p} show other.md 補足 -a joined.md
  {p} front memo.md --set title=議事録
  {p} view memo.md --lossless -o memo.yaml && {p} restore memo.yaml -o copy.md
"""


def prompt_text(call):
    """起動した呼び方（call）に置き換えた、LLM 向けの使い方。"""
    return PROMPT.replace("{p}", call)
