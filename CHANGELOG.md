# Changelog

## 0.0.2 - 2026-12-14

### 追加

- `uv run md-yaml`・`uvx`・`uv tool install` で起動できるパッケージ（`src/md_yaml/`、`pyproject.toml`）。実行時の追加パッケージはありません。`python3 md-yaml.py` も引き続き使えます。
- ライブラリとして使う `load`・`toc`・`show`・`set_front`・`MdYamlError`。
- `--help` の「調べる → 抜き出す → 結合する」の流れと、各コマンドの使用例。

### 修正

- `view` と `front --set`／`--set-list` の出力が、特殊な文字（U+2028・U+2029、U+00A0・BOM・制御文字と絵文字の組み合わせなど）で YAML として読めなくなる不具合。
- `front` で複数行の値を持つ項目を書き換えると、front matter が壊れる不具合（一覧の途中の行頭コメント、複数行の `[ ]`、行頭に続く引用符の文字列）。

### 変更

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
