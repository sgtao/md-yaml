# md-yaml

Markdown の見出し構成を YAML で見て、節を ID か見出し名で抜き出し、front matter を追加・編集する小さな道具です。
本体は `md-yaml.py` の 1 ファイルです。変更の履歴は [CHANGELOG.md](CHANGELOG.md) にあります。

## 必要なもの

- Python 3.9 以上。標準ライブラリだけで動きます（追加のパッケージは要りません）。

## 使い方

```bash
python3 md-yaml.py toc FILE...                      # ID 付きの見出し一覧
python3 md-yaml.py view FILE [ID...]                # front matter と見出しの入れ子を YAML で
python3 md-yaml.py show FILE [節...] [--until 節]   # 節の Markdown を、そのまま出す
python3 md-yaml.py front FILE [--set 項目=値]... [--set-list 項目=a,b]... [-i]
python3 md-yaml.py --help
```

- **節**は、ID（`h2@0003` の形）か、見出し名の完全一致で指定します。
- **ID** は `h<深さ>@<通し番号 4 桁>` です。通し番号は、ファイルの先頭からの見出しの順です。ファイルを直すと変わるので、抜き出す前に `toc` で確かめます。深さが実際の見出しと違う ID は「ない節」になります。
- `show` は、節の範囲をバイトのまま出します（見出し・子の節・コードの囲みを含む）。`--until` は、先頭からその節の手前までです。節も指定したときは、`--until` の範囲を先に出し、そのあと節を指定の順に出します。末尾が改行でないときだけ、改行を 1 つ足します。
- `front` は、`-i` を付けたときだけファイルを書きます。付けないと、書き換えた後の文書全体を標準出力に出します。`--set`・`--set-list` がなければ、front matter の中身を出します。`FILE` に `-` を書くと、標準入力から読みます（`-i` とは併用できません）。
- 拡張子が `.md`（大文字小文字は問わない）でないファイルを読むと、「Markdown ではないかもしれません」という警告を標準エラーに出して、処理は続けます。

## 使用例

この `README.md` を入力にした例です。このフォルダで実行します。`$` の行が命令で、続く行がその出力です。

### 見出しの一覧を見る

```console
$ python3 md-yaml.py toc README.md
h1@0001 md-yaml (L1)
  h2@0002 必要なもの (L6)
  h2@0003 使い方 (L10)
  h2@0004 使用例 (L26)
    h3@0005 見出しの一覧を見る (L30)
    h3@0006 1 つの節を抜き出す (L52)
    h3@0007 先頭から 1 つの節の手前まで出す (L61)
    h3@0008 節を YAML で見る (L71)
    h3@0009 front matter を足した結果を確かめる (L91)
    h3@0010 節を組み合わせて 1 つのファイルにする (L112)
  h2@0011 決まり (L121)
  h2@0012 終了コード (L130)
  h2@0013 検査 (L138)
  h2@0014 制限 (L149)
  h2@0015 ライブラリとして使う (L155)
  h2@0016 ライセンス (L175)
```

### 1 つの節を抜き出す

```console
$ python3 md-yaml.py show README.md 必要なもの
## 必要なもの

- Python 3.9 以上。標準ライブラリだけで動きます（追加のパッケージは要りません）。
```

### 先頭から 1 つの節の手前まで出す

```console
$ python3 md-yaml.py show README.md --until 必要なもの
# md-yaml

Markdown の見出し構成を YAML で見て、節を ID か見出し名で抜き出し、front matter を追加・編集する小さな道具です。
本体は `md-yaml.py` の 1 ファイルです。変更の履歴は [CHANGELOG.md](CHANGELOG.md) にあります。
```

### 節を YAML で見る

ID は、上の `toc` で調べたものです。

```console
$ python3 md-yaml.py view README.md h2@0014
file: "README.md"
sections:
  - id: "h2@0014"
    level: 2
    title: "制限"
    line: 149
    lines: 5
    chars: 146
    body: |2-
      - `front` が扱うのは、文字列の項目と、文字列の一覧だけです。入れ子の項目は扱えません。`--set-list` の要素に `,` は含められません。
      - `show` と `view` は、ファイル 1 つに対して使います。
      - 項目の削除、節の移動・書き換え、目次の生成はできません。
```

### front matter を足した結果を確かめる

`-i` がないので、ファイルは変わりません。

```console
$ python3 md-yaml.py front README.md --set title=md-yaml --set-list tags=markdown,yaml | head -5
---
title: "md-yaml"
tags: ["markdown", "yaml"]
---
# md-yaml
```

書き込むときは、コピーで確かめてから `-i` を付けます。

```bash
cp README.md copy.md
python3 md-yaml.py front copy.md --set title=md-yaml -i
python3 md-yaml.py front copy.md
```

### 節を組み合わせて 1 つのファイルにする

```bash
{ python3 md-yaml.py show README.md --until 必要なもの
  printf -- '---\n'
  python3 md-yaml.py show README.md 終了コード 制限
} > summary.md
```

## 決まり

- 見出しは `#`〜`######` だけです。`#tag` のように `#` の後に空白がないものは見出しにしません。コードの囲みの中と、front matter の中の `#` も見出しにしません。閉じの `#`（`## 注意 ##`）は名前に含めません。下線の見出し（Setext 形式）は対象外です。
- 入れ子は見出しの深さで決めます。段の飛びや、H1 より前の見出しがあっても、そのまま並べます。最初の見出しより前の文は `preamble` に出します。
- 改行は LF と CRLF のどちらも扱えます。BOM は読みますが、出力には出しません（`front -i` は元のファイルの BOM を保ちます）。
- `front` は、指定した項目の行と、その続きの行だけを変えます。ほかの行は 1 バイトも変えません。項目がないときは front matter の最後に足し、front matter がない文書には先頭に作ります。
- 指定した項目が front matter に 2 つあるときは、どれを直すか決められないので止まります。
- `-i` は、結果が元と同じなら書きません。権限と symlink を保ちます。

## 終了コード

| 値 | 意味 |
|---|---|
| 0 | 成功（拡張子の警告を出した場合も含む） |
| 1 | 失敗（理由を標準エラーに出す）。ない節、同じ名前の節が複数、UTF-8 でない、読めない、重複する項目 |
| 2 | 引数の誤り（例：`--set` に `=` がない、`-` と `-i` の併用、節も `--until` もない `show`） |

## 検査

```bash
python3 -m unittest discover -s tests
```

- 期待値は手で書いています。見本は架空の文章だけです。
- `tests/test_readback_ruby.py` は、git 管理下の `.md` で、`view` の YAML を `/usr/bin/ruby` が読めるかを確かめます（ruby か git の管理がなければ飛ばします）。
- `tests/test_md_yaml_speed.py` は、1 MB の見本で各コマンドが 2 秒以内に終わるかを確かめます。
- `tests/test_readme.py` は、この README の使用例の出力が、実際の出力と同じかを確かめます。

## 制限

- `front` が扱うのは、文字列の項目と、文字列の一覧だけです。入れ子の項目は扱えません。`--set-list` の要素に `,` は含められません。
- `show` と `view` は、ファイル 1 つに対して使います。
- 項目の削除、節の移動・書き換え、目次の生成はできません。

## ライブラリとして使う

`load`・`toc`・`show`・`set_front`・`MdYamlError` の 5 つを import して使えます。ライブラリの呼び出しは標準出力と標準エラーに何も書かず、失敗は `MdYamlError` になります。このフォルダで `uv run python 例.py`（または `PYTHONPATH=src python3 例.py`）で動きます。

```python
from md_yaml import load, toc, show, set_front, MdYamlError

doc = load("README.md")                  # 文書を読む
print("\n".join(toc(doc)[:3]))           # 見出しの一覧（行の list）
print(show(doc, "必要なもの"), end="")    # 節の Markdown（str）
print(set_front("# メモ\n", values={"title": "x"}, lists={"tags": ["a"]}), end="")

try:
    show(doc, "ない節")
except MdYamlError as e:
    print(f"失敗: {e}")
```

`show` は `show(doc, "節", "h2@0003", until="節")` のように、ID か見出し名を並べて指定します。`set_front` は、書き換えた本文を返すだけで、ファイルは書きません。

## ライセンス

[MIT License](LICENSE)
