# md-yaml

Markdown の見出し構成を YAML で見て、節を ID か見出し名で抜き出し、front matter を追加・編集し、YAML を直して Markdown に戻す小さな道具です。
本体は `src/md_yaml/` の Python パッケージで、`md-yaml.py` はその入口です。変更の履歴は [CHANGELOG.md](CHANGELOG.md) にあります。

## 必要なもの

- Python 3.9 以上。標準ライブラリだけで動きます（実行に追加のパッケージは要りません）。

## 入れ方と起動

[uv](https://docs.astral.sh/uv/) があれば、リポジトリを取得せずに、最新のリリースを入れられます。

```bash
uv tool install https://github.com/sgtao/md-yaml/releases/latest/download/md-yaml.tar.gz
```

- 新しい版にするときは `uv tool upgrade md-yaml` を実行します。
- 入れずに使うときは `uvx --isolated --refresh --from https://github.com/sgtao/md-yaml/releases/latest/download/md-yaml.tar.gz md-yaml --help` のように起動します。`--refresh` がないと、前に取得した版のまま動くことがあります。`--isolated` がないと、`uv tool install` で入れた版があるときは、その版が動きます。
- 版を固定するときは、[Releases](https://github.com/sgtao/md-yaml/releases) にある版の入った wheel の URL を指定します。
- PyPI には公開していないので、`uv tool install md-yaml` のように名前だけでは入りません。
- 入れた後に `md-yaml` が見つからないときは、`uv tool update-shell` を実行して、端末を開き直します。
- 消すときは `uv tool uninstall md-yaml` を実行します。

リポジトリを手元に置くときは、次のどれかで起動します。

```bash
python3 md-yaml.py --help                        # 何も入れずに、このフォルダの md-yaml.py を起動する
uv run md-yaml --help                            # uv を使う。このフォルダで実行する
uvx --from /path/to/md-yaml md-yaml --help       # uv を使う。別のフォルダから起動する
uv tool install /path/to/md-yaml                 # uv を使う。md-yaml コマンドとして入れる
```

`--help` の使用例は、`python3 md-yaml.py` で起動したときは打ったとおりのパスで、それ以外は `md-yaml` で出ます。`uv run` や `uvx` で起動していて `md-yaml` コマンドを入れていないときは、例の `md-yaml` を `uv run md-yaml` や `uvx --from /path/to/md-yaml md-yaml` に読み替えます。

## 使い方

```bash
python3 md-yaml.py toc FILE...                      # ID 付きの見出し一覧
python3 md-yaml.py view FILE [ID...] [--fix-levels]  # front matter と見出しの入れ子を YAML で
python3 md-yaml.py show FILE [節...] [--until 節]   # 節の Markdown を、そのまま出す
python3 md-yaml.py front FILE [--set 項目=値]... [--set-list 項目=a,b]... [-i]
python3 md-yaml.py view FILE [ID...] --lossless     # 元に戻せる形の YAML
python3 md-yaml.py set FILE.yaml 節 [--set 項目=値]... [--set-list 項目=a,b]... [--unset 項目]... [-i]
python3 md-yaml.py restore FILE.yaml                # その YAML から Markdown を作る
python3 md-yaml.py --help
python3 md-yaml.py --prompt                       # LLM 向けの使い方（手順と注意）
python3 md-yaml.py --version                        # 版を出す（-V も同じ）
```

結果は標準出力に出ます。ファイルに書くときは、どのコマンドにも次のオプションを付けられます。

```bash
python3 md-yaml.py show FILE 節 -o OUT      # OUT に書く。すでにあるときは、上書きするかを聞く
python3 md-yaml.py show FILE 節 -o OUT -y   # 聞かずに上書きする
python3 md-yaml.py show FILE 節 -a OUT      # OUT の最後に足す。なければ新しく作る
```

手順と注意は `md-yaml --prompt`（LLM 向けの使い方）に、各コマンドの使い方と使用例は `<コマンド> --help`（例：`show --help`）にあります。

- **節**は、ID（`h2@0003` の形）か、見出し名の完全一致で指定します。
- **ID** は `h<深さ>@<通し番号 4 桁>` です。通し番号は、ファイルの先頭からの見出しの順です。ファイルを直すと変わるので、抜き出す前に `toc` で確かめます。深さが実際の見出しと違う ID は「ない節」になります。
- `show` は、節の範囲をバイトのまま出します（見出し・子の節・コードの囲みを含む）。`--until` は、先頭からその節の手前までです。節も指定したときは、`--until` の範囲を先に出し、そのあと節を指定の順に出します。末尾が改行でないときだけ、改行を 1 つ足します。
- `front` は、`-i` を付けたときだけファイルを書きます。付けないと、書き換えた後の文書全体を標準出力に出します。`--set`・`--set-list` がなければ、front matter の中身を出します。`FILE` に `-` を書くと、標準入力から読みます（`-i` とは併用できません）。
- `view` の `--fix-levels` は、h1→h2→h6 のような深さの飛びを h1→h2→h3 のようにつめて、`level` を親の 1 つ下にします。最上位の見出しの `level` と、元の Markdown の見出しを指す `id` は変えません。
- `view --lossless` は、本文の前後の空行、見出し行の書き方、改行コードなども残した YAML を出します。`restore` は、この YAML だけから Markdown を作ります（`-` で標準入力）。直していなければ、元と 1 バイトも違いません。ID を指定して出した YAML は、同じ節を `show` で出したのと同じ内容に戻ります。通常の `view` の出力は戻せません。
- YAML を直すと、戻した Markdown に反映します。本文は `body: |2+` の下の字下げを保って直します。節を消すには `- id:` の行から、字下げが同じか浅い次の行の手前までを消し（子の節も消えます。`sections:` の下が空になれば、その行も消します）、足すには `level`・`title`・`body` を持つ項目を並べます。
- `-o` と `-a` は、標準出力に出すのと同じ内容を書きます。失敗したときは、出力先を変えません。入力と同じファイル（標準入力から読むときは、標準入力が指すファイル）は指定できません。出力先のフォルダは作りません。
- 拡張子が `.md`（大文字小文字は問わない）でないファイルを読むと、「Markdown ではないかもしれません」という警告を標準エラーに出して、処理は続けます。

## 節に項目を付ける

`set` は、`view --lossless` の YAML の節に、要約やキーワードなどの項目を足します。中身は人や LLM が書いて渡します（md-yaml は作りません）。次の例は、「概要」の節がある `memo.md` に対して、そのまま実行できます。

```bash
python3 md-yaml.py view memo.md --lossless -o memo.yaml
python3 md-yaml.py set memo.yaml 概要 --set summary=打ち合わせの要点 --set-list keywords=会議,予定 -i
python3 md-yaml.py set memo.yaml 概要
python3 md-yaml.py set memo.yaml 概要 --unset keywords -i
python3 md-yaml.py restore memo.yaml -o memo-new.md
```

項目を付けた節は、YAML で次の形になります。

```yaml
  - id: "h2@0002"
    level: 2
    title: "概要"
    meta:
      summary: "打ち合わせの要点"
      keywords: ["会議", "予定"]
```

- 項目は節の `meta:` の下にまとめます。同じ名前があれば置き換えます。`--unset` で消し、項目がなくなると `meta:` も消えます。
- `restore` は `meta:` を使わず、元の Markdown と同じものに戻します。
- 元の文書を直して `view` し直した YAML には、前に付けた項目は入りません。
- 上の YAML の字下げは、節の入れ子の深さで変わります（`# 見出し` の下の節なら、さらに深くなります）。
- `meta:` を手で書くときは、値を `"..."` か `["...", "..."]` の形にします。項目名は、`true`・`null`・数・日付のように YAML が文字列以外と読む名前を使えません（`set` が断ります）。

## 使用例

この `README.md` を入力にした例です。このフォルダで実行します。`$` の行が命令で、続く行がその出力です。

### 見出しの一覧を見る

```console
$ python3 md-yaml.py toc README.md
h1@0001 md-yaml (L1)
  h2@0002 必要なもの (L6)
  h2@0003 入れ方と起動 (L10)
  h2@0004 使い方 (L36)
  h2@0005 節に項目を付ける (L71)
  h2@0006 使用例 (L100)
    h3@0007 見出しの一覧を見る (L104)
    h3@0008 1 つの節を抜き出す (L129)
    h3@0009 先頭から 1 つの節の手前まで出す (L139)
    h3@0010 節を YAML で見る (L150)
    h3@0011 front matter を足した結果を確かめる (L175)
    h3@0012 節を組み合わせて 1 つのファイルにする (L196)
  h2@0013 LLM に頼むとき (L206)
  h2@0014 決まり (L259)
  h2@0015 終了コード (L275)
  h2@0016 検査 (L283)
  h2@0017 制限 (L296)
  h2@0018 ライブラリとして使う (L307)
  h2@0019 ライセンス (L327)
```

### 1 つの節を抜き出す

```console
$ python3 md-yaml.py show README.md 必要なもの
## 必要なもの

- Python 3.9 以上。標準ライブラリだけで動きます（実行に追加のパッケージは要りません）。

```

### 先頭から 1 つの節の手前まで出す

```console
$ python3 md-yaml.py show README.md --until 必要なもの
# md-yaml

Markdown の見出し構成を YAML で見て、節を ID か見出し名で抜き出し、front matter を追加・編集し、YAML を直して Markdown に戻す小さな道具です。
本体は `src/md_yaml/` の Python パッケージで、`md-yaml.py` はその入口です。変更の履歴は [CHANGELOG.md](CHANGELOG.md) にあります。

```

### 節を YAML で見る

ID は、上の `toc` で調べたものです。

```console
$ python3 md-yaml.py view README.md h2@0017
file: "README.md"
sections:
  - id: "h2@0017"
    level: 2
    title: "制限"
    line: 296
    lines: 10
    chars: 730
    body: |2-
      - `front` が扱うのは、文字列の項目と、文字列の一覧だけです。入れ子の項目は扱えません。`--set-list` の要素に `,` は含められません。
      - `show` と `view` は、ファイル 1 つに対して使います。
      - `set` は 1 回に 1 節です。項目の値は文字列か文字列の一覧だけで、一覧の要素に `,` は含められません。
      - front matter の項目の削除、節の移動、目次の生成のコマンドはありません。節の削除・書き換え・追加は、`view --lossless` の YAML を直して `restore` でできます。
      - front matter が YAML として正しくない文書は、`view` の出力全体が YAML として読めません（`--lossless` の出力は `restore` で戻せます）。
      - `--lossless` の `body: |2+` は、末尾の空行も本文の一部です。エディタが空行を削ったり足したりすると、戻した Markdown も変わります。
      - front matter の YAML をすべては解釈しません。`&x` の付いた値を書き換えると、後ろの `*x` が参照先を失います。入れ子の中の複数行の引用符で、続きの行が `-` の直後に文字が来る形（`-x`）で始まると、正しく書き換えられないことがあります。大事なファイルは、`-i` を付ける前に結果を確かめてください。
      - `front` は、項目を `項目:` の形の行で探します。`title : a`（コロンの前に空白）や `"title": a`（引用符つきの項目名）は見つけられず、同じ名前の項目が増えます。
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
python3 md-yaml.py show README.md --until 必要なもの -o summary.md &&
  printf -- '---\n' >> summary.md &&
  python3 md-yaml.py show README.md 終了コード 制限 -a summary.md
```

`&&` でつなぐと、途中の節が見つからないときに、そこで止まり、終了コードが 0 以外になります。

## LLM に頼むとき

[skills/md-yaml/SKILL.md](skills/md-yaml/SKILL.md) は、LLM に md-yaml の使い方を伝える文書です。スキルを読める道具では、このリポジトリを手元に置いて、`scripts/install.sh` でスキルのフォルダに入れます。ほかの LLM では、`SKILL.md` の中身を依頼文と一緒に渡します。

```bash
bash scripts/install.sh --dry-run                # 何も書かずに、配置先を確かめる
bash scripts/install.sh                          # Claude Code の ~/.claude/skills に入れる
bash scripts/install.sh --target all             # claude・agents・antigravity の配置先に入れる
bash scripts/install.sh --target copilot         # GitHub Copilot の ~/.copilot/skills に入れる
bash scripts/install.sh --scope project --project-dir /path/to/app   # プロジェクトの中に入れる
bash scripts/install.sh --uninstall              # 消す（入れたときと同じ --target・--scope を付ける）
bash scripts/install.sh --zip                    # Claude.ai などに上げる md-yaml.zip を dist/ に作る
```

入るのは `SKILL.md` だけです。`md-yaml` コマンドは、[入れ方と起動](#入れ方と起動) の手順で別に入れます。ほかの指定は `bash scripts/install.sh --help` で分かります。

Claude Code では、`/plugin` でもスキルを入れられます。このリポジトリは、プラグインとマーケットプレイスを兼ねています。Claude Code の中で、次の 2 つを順に打ちます。

```
/plugin marketplace add sgtao/md-yaml
/plugin install md-yaml@md-yaml
```

端末から打つときは、`claude plugin marketplace add sgtao/md-yaml` と `claude plugin install md-yaml@md-yaml` です。

- 入るのはスキルだけです。`md-yaml` コマンドは別に入れます（[入れ方と起動](#入れ方と起動) の手順）。
- 入ったスキルの呼び名は `/md-yaml:md-yaml` です（プラグイン名：スキル名）。
- `install.sh` で `~/.claude/skills/md-yaml` に入れてあると、同じスキルが二重に読み込まれます。どちらか一方にしてください（`bash scripts/install.sh --uninstall` で消せます）。
- 版は `.claude-plugin/plugin.json` の `version` で決まります。版を上げるまで、利用者には新しいスキルが届きません。
- 命令の形は、[Claude Code のプラグインの文書](https://code.claude.com/docs/en/plugins/install.md) で確かめました。

依頼文には、対象のファイル、取り出す節、出力先を書きます。節の名前が分からないときは、欲しい内容を書けば、LLM が `toc` で探します。

2 つの文書から節を集めて、1 つのファイルにする例：

```text
md-yaml を使って、次の節を 1 つのファイルに結合するスクリプト join.sh を作り、実行してください。
対象：notes/meeting.md、notes/plan.md
取り出す節：meeting.md の先頭から「議論」の手前まで、plan.md の「日程」と「担当」（この順）
出力先：out/summary.md（あれば作り直してよい）
文書の間には区切り線（---）を入れてください。できたら、見出しの一覧を見せてください。
```

同じ名前の節を、複数の文書から集める例：

```text
md-yaml を使って、各週の報告から同じ節を集めるスクリプト collect.sh を作ってください。まだ実行しないでください。
対象：reports/ の中の .md すべて（ファイル名の順）
取り出す節：「課題」。この節がない文書は飛ばして、最後にその文書名を表示する
出力先：issues.md（すでにあるときは、上書きせずに止まる）
それぞれの節の前に、元のファイル名を 1 行入れてください。
```

## 決まり

- 見出しは `#`〜`######` だけです。`#tag` のように `#` の後に空白がないものは見出しにしません。コードの囲みの中と、front matter の中の `#` も見出しにしません。閉じの `#`（`## 注意 ##`）は名前に含めません。下線の見出し（Setext 形式）は対象外です。
- 入れ子は見出しの深さで決めます。段の飛びや、H1 より前の見出しがあっても、そのまま並べます。最初の見出しより前の文は `preamble` に出します。
- 改行は LF と CRLF のどちらも扱えます。BOM は読みますが、出力には出しません（`front -i` は元のファイルの BOM を保ちます）。
- `front` は、指定した項目の行と、その値の続きの行だけを変えます。ほかの行は 1 バイトも変えません。項目がないときは front matter の最後に足し、front matter がない文書には先頭に作ります。書き換える項目の行の後ろのコメント（`title: a # memo` の `# memo`）と、値の中の字下げしたコメントは、古い値と一緒に消えます。
- 値の続きは、字下げした行と `-` の行です。引用符や `[ ]`・`{ }` が閉じていないときは、行頭から始まる行も、閉じるまで値の続きとします。値の途中にある行頭のコメントは、消さずに書き換えた行の後ろに残します。引用符や括弧の閉じ方が YAML として正しくないときは、字下げと `-` の行だけを値とします。
- `view` は、制御文字・U+00A0・U+2028・BOM など、そのままでは YAML が読めなくなる文字だけを `\uXXXX` の形にします。`front` が書く値も同じです。日本語や絵文字はそのまま出します。
- `restore` の戻し先に元のファイルを指定すると、元の内容は置き換わります。別の名前に書いて違いを確かめてから置き換えます。ID を指定して出した YAML は選んだ節だけなので、元の文書に上書きすると、ほかの内容がなくなります（`restore` は注意を出します）。
- `restore` は、読めない形、`meta:` の外の知らない項目、組み立てた見出しが YAML と合わない直し方（本文に見出しを書き足す、コードの囲みを閉じ忘れる、など）のときは、理由を出して何も書きません。`id`・`line`・`lines`・`chars`・`file` は使いません。`heading` は、元の見出し行の書き方です。`heading` が `title`・`level` と合わないとき（どれを直した場合も）は、`title` と `level` から `## 名前` の形で作り直し、標準エラーに注意を出します。名前を直すときは、`heading` ではなく `title` を直します。
- `-a` は、ファイルの最後が改行でないときだけ、改行を 1 つ足してからつなぎます。空行や区切り線は足しません。
- `-o` の確認は、端末で実行したときだけ出ます。スクリプトの中などで聞けないときは、書かずに止まります。上書きしても、権限・symlink・hard link を保ちます。読み取り専用のファイルは上書きしません。
- `-o`・`-a` に `-` を書くと、標準出力に出します。
- 指定した項目が front matter に 2 つあるときは、どれを直すか決められないので止まります。
- `-i` は、結果が元と同じなら書きません。権限・symlink・hard link を保ちます。読み取り専用のファイルは書き換えません。

## 終了コード

| 値 | 意味 |
|---|---|
| 0 | 成功（拡張子の警告を出した場合も含む） |
| 1 | 失敗（理由を標準エラーに出す）。ない節、同じ名前の節が複数、`restore` と `set` で読めない YAML（`view --lossless` でないものを含む）、ない項目の `set --unset`、UTF-8 でない、読めない、重複する項目、`-o` の出力先がすでにある（上書きしないと答えた、または端末でなく `-y` もない）、書けない |
| 2 | 引数の誤り（例：`--set` に `=` がない、`-` と `-i` の併用、`-o` と `-a` の併用、`--lossless` と `--fix-levels` の併用、`set` での `-a`、出力先が入力と同じ、節も `--until` もない `show`） |

## 検査

```bash
python3 -m unittest discover -s tests
```

- 期待値は手で書いています。見本は架空の文章だけです。
- `tests/test_readback_ruby.py` は、git 管理下の `.md` で、`view` の YAML を `/usr/bin/ruby` が読めるかを確かめます（ruby か git の管理がなければ飛ばします）。
- `tests/test_md_yaml_speed.py` は、1 MB の見本で各コマンドが 2 秒以内に終わるかを確かめます。
- `tests/test_readme.py` は、この README の使用例の出力が、実際の出力と同じかを確かめます。
- `tests/test_api.py` は公開 API、`tests/test_help.py` は `--help` の使用例、`tests/test_yaml_safety.py` は特殊な文字と複数行の値（`ruby` がなければ一部を飛ばします）を確かめます。
- `tests/test_output.py` は `-o`・`-a`・`-y`、`tests/test_levels_version.py` は `--fix-levels` と版、`tests/test_prompt.py` は `--prompt` の例と `SKILL.md`・プラグインの設定、`tests/test_skill.py` はこの README の依頼文の例、`tests/test_restore.py` は `view --lossless` と `restore` の往復、`tests/test_meta.py` は `set` と項目のある YAML の `restore`、`tests/test_install.py` は `scripts/install.sh` を確かめます。

## 制限

- `front` が扱うのは、文字列の項目と、文字列の一覧だけです。入れ子の項目は扱えません。`--set-list` の要素に `,` は含められません。
- `show` と `view` は、ファイル 1 つに対して使います。
- `set` は 1 回に 1 節です。項目の値は文字列か文字列の一覧だけで、一覧の要素に `,` は含められません。
- front matter の項目の削除、節の移動、目次の生成のコマンドはありません。節の削除・書き換え・追加は、`view --lossless` の YAML を直して `restore` でできます。
- front matter が YAML として正しくない文書は、`view` の出力全体が YAML として読めません（`--lossless` の出力は `restore` で戻せます）。
- `--lossless` の `body: |2+` は、末尾の空行も本文の一部です。エディタが空行を削ったり足したりすると、戻した Markdown も変わります。
- front matter の YAML をすべては解釈しません。`&x` の付いた値を書き換えると、後ろの `*x` が参照先を失います。入れ子の中の複数行の引用符で、続きの行が `-` の直後に文字が来る形（`-x`）で始まると、正しく書き換えられないことがあります。大事なファイルは、`-i` を付ける前に結果を確かめてください。
- `front` は、項目を `項目:` の形の行で探します。`title : a`（コロンの前に空白）や `"title": a`（引用符つきの項目名）は見つけられず、同じ名前の項目が増えます。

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

`show` は `show(doc, "節", "h2@0003", until="節")` のように、ID か見出し名を並べて指定します。`set_front` は、書き換えた本文を返すだけで、ファイルは書きません。版は `md_yaml.__version__` で分かります。

## ライセンス

[MIT License](LICENSE)
