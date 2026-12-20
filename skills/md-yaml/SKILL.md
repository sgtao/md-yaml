---
name: md-yaml
description: Markdown の見出し構成を調べ、必要な節だけを原文のまま抜き出して、1 つのファイルに結合する（md-yaml コマンドを使う）。front matter の追加・更新と、見出しの入れ子の YAML 出力、直した YAML を Markdown に戻すことと、YAML の節に要約やキーワード（summary・keywords）を付けることもできる。「この節だけ抜き出して」「複数の MD から節を集めて 1 つにして」「節を結合するスクリプトを作って」「見出しの一覧を出して」「front matter に title を付けて」「MD の構成を YAML にして」「YAML で直して MD に戻して」「節ごとの要約とキーワードを YAML に付けて」と言われたときに使う。文章の要約や書き直しだけの依頼には使わない。
---

# md-yaml：Markdown の節を調べて、抜き出して、結合する

使い方の手順は、コマンドの `md-yaml --prompt` が出します。手順と注意は、そこに書いてあります。

## 始める

1. `md-yaml --version` で版を確かめる。版が出ない、0.0.6 より古い、または `--prompt` がない（終了コード 2 で使い方が出る）ときは、利用者に `uv tool upgrade md-yaml` を示して、上げてよいかを聞く。断られたら、`md-yaml <コマンド> --help` を読んで、入っている版で続ける（`-o`・`-a` は 0.0.3 以上、`view --lossless`・`restore` は 0.0.4 以上、`set` は 0.0.6 以上）。
2. `md-yaml --prompt` を実行して、出た手順に従う。
3. どのコマンドも、初めて使う前に `md-yaml <コマンド> --help` を読む（toc・view・show・front・set・restore）。調べるだけの `toc` も同じ。

コマンドがないときは、勝手に入れずに、下の入れ方を示して利用者に確かめる。md-yaml のフォルダが手元にあれば、`python3 /path/to/md-yaml/md-yaml.py` で同じことができる。

## 入れ方（利用者が決めたときだけ）

[uv](https://docs.astral.sh/uv/) が必要。

```sh
uv tool install https://github.com/sgtao/md-yaml/releases/latest/download/md-yaml.tar.gz
```

- 版が上がらなければ、上の命令をもう一度実行する。
- PyPI には公開していない。名前だけの `uv tool install md-yaml` や `uvx md-yaml` は使わない（同じ名前の別のものが入るおそれがある）。
- 入れずに使うときは `uvx --isolated --refresh --from <上の URL> md-yaml` と打つ。取得を伴うので、先に利用者に確かめる。

## 安全の決まり

- 利用者のファイルに書く前に、上書きしてよいかを確かめる。`-y` は、作り直してよい出力先だけに付ける。
- 出力先があって止まったからといって `-y` を足さず、利用者に確かめる。
- 入れる・取得するコマンドは、利用者に確かめてから実行する。
- restore の戻し先に元のファイルを指定しない。別の名前に書いて、違いを確かめてから置き換える。
- `front` の `-i` は、先に写しで試してから書く。
- 結果は `>` ではなく `-o`・`-a` で書く。`>` で入力と同じファイルを指定すると、中身が消える。
