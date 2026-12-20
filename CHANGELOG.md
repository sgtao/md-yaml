# CHANGELOG

## 0.0.6 - 未リリース

### 追加

- `set FILE.yaml 節`：`view --lossless` の YAML の節に、要約やキーワードなどの項目（文字列か文字列の一覧）を足します。`--set`・`--set-list`・`--unset`・`-i` が使えます。指定がなければ、その節の項目を出します。

### 変更

- `restore` は、節の `meta:` の項目を使わずに戻します（使わなかった節の数を標準エラーに出します）。`meta:` のない YAML の結果と、`toc`・`view`・`show`・`front` の動作は変えていません。

## 0.0.5 - 2026-12-21

### 追加

- `--prompt`：LLM 向けの使い方（手順と注意）を出します。
- `.claude-plugin/`：Claude Code の `/plugin marketplace add sgtao/md-yaml` でスキルを入れられます。README に手順を書きました。

### 変更

- `SKILL.md` は呼び出し条件、入れ方、安全の決まりと、`--prompt`・`<コマンド> --help` を読む指示に絞りました。手順は `--prompt` に移しました。
- `md-yaml --help` はコマンドの一覧と案内だけにしました。`toc`・`view`・`show`・`front`・`restore` の動作は変えていません。

## 0.0.4 - 2026-12-20

### 追加

- `view --lossless`：Markdown に戻せる形の YAML を出します。本文の前後の空行、見出し行の書き方、改行コード（CRLF）、BOM、末尾の改行の有無、front matter の区切りも残します。ID を指定すると、その節だけを出します。
- `restore FILE`：`view --lossless` の YAML から Markdown を作ります（`-` で標準入力。`-o`・`-a`・`-y` も使えます）。YAML を直していなければ、元の文書と 1 バイトも違いません。ID を指定して出した YAML からは、同じ節を `show` で出したのと同じ内容になります。YAML の本文の直し、節の削除・追加、名前と深さの直しは、戻した Markdown に反映します。読めない形や、見出しの構成が合わない直し方は、何も書かずに止まります。節だけの YAML を戻すときと、元の見出し行を使わずに作り直すときは、標準エラーに注意を出します。
- スキル用のインストーラー `scripts/install.sh`：md-yaml のスキル（`SKILL.md`）を、各ツールのスキルのフォルダに入れたり消したりします。対象は Claude Code（既定）・Codex や Gemini 向けの `~/.agents`・GitHub Copilot・Antigravity で、利用者全体かプロジェクトの中を選べます。`--zip` で Claude.ai などに上げる ZIP を作り、`--dry-run` で配置先を先に確かめられます。`md-yaml` コマンドは入りません。

### 変更

- コマンドの一覧と `--help` に、`restore` と `--lossless` を足しました。オプションを付けないときの、これまでのコマンドの結果は変わりません。

### 制限

- `restore` が読めるのは `view --lossless` の形だけです。通常の `view` の出力は戻せません。
- `body: |2+` の指定は変えないでください。塊の末尾の空行も本文の一部です。
- front matter が YAML として正しくない文書は、出力全体が YAML として読めません（`restore` では戻せます）。
- `--lossless` と `--fix-levels` は併用できません。

## 0.0.3 - 2026-12-19

### 追加

- どのコマンドでも使える出力のオプション。`-o FILE` はファイルに書き（すでにあるときは端末で確認し、`-y` で聞かずに上書き）、`-a FILE` はファイルの最後に足します（なければ新しく作ります）。どちらもなければ、これまでどおり標準出力に出します。
- `view --fix-levels`：h1→h2→h6 のような見出しの深さの飛びをつめて、`level` を親の 1 つ下にします。
- `--version`（`-V`）と `md_yaml.__version__`。
- LLM に使い方を伝える `skills/md-yaml/SKILL.md` と、README の依頼文の例。

### 変更

- `--help` の結合の例を、`>` から `-o`・`-a` に変えました。オプションを付けないときの、各コマンドの結果は変わりません。

## 0.0.2 - 2026-12-14

### 追加

- `uv run md-yaml`・`uvx`・`uv tool install` で起動できるパッケージ（`src/md_yaml/`、`pyproject.toml`）。実行時の追加パッケージはありません。このフォルダの `python3 md-yaml.py` も引き続き使えます（下の「変更」を参照）。
- ライブラリとして使う `load`・`toc`・`show`・`set_front`・`MdYamlError`。
- `--help` の「調べる → 抜き出す → 結合する」の流れと、各コマンドの使用例。

### 修正

- `view` と `front --set`／`--set-list` の出力が、特殊な文字（U+2028・U+2029、U+00A0・BOM・制御文字と絵文字の組み合わせなど）で YAML として読めなくなる不具合。
- `front` で複数行の値を持つ項目を書き換えると、front matter が壊れる不具合（一覧の途中の行頭コメント、複数行の `[ ]`、行頭に続く引用符の文字列）。
- `front` で項目を書き換えると、直後にある `-x:` の形（`-` で始まる名前）の項目も消える不具合。

### 変更

- `md-yaml.py` は入口だけになり、本体は `src/md_yaml/` に移りました。**`md-yaml.py` だけをコピーして使っていた場合は、そのままでは動きません。** `src/` も一緒に置くか、このフォルダの `md-yaml.py` への symlink で呼んでください。
- `view` と `front` で、特殊な文字を含む文字列は、その文字だけを `\uXXXX` の形にします（以前は日本語なども `\uXXXX` になりました）。

## 0.0.1 - 2026-12-13

最初の版。

### 追加

- `toc`：ID 付きの見出し一覧。
- `view`：front matter と見出しの入れ子を YAML で出す。ID を指定すると、その節だけ。
- `show`：節を ID か見出し名で抜き出す。`--until` で、先頭から節の手前まで。
- `front`：front matter の項目の追加・更新（`--set`・`--set-list`、`-i` で書き込み）。
- 拡張子が `.md` でないファイルを読んだときの警告。
- MIT ライセンス。
