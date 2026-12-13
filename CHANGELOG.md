# Changelog

## 0.0.1 - 2026-12-13

最初の版。

### 追加

- `toc`：ID 付きの見出し一覧。
- `view`：front matter と見出しの入れ子を YAML で出す。ID を指定すると、その節だけ。
- `show`：節を ID か見出し名で抜き出す。`--until` で、先頭から節の手前まで。
- `front`：front matter の項目の追加・更新（`--set`・`--set-list`、`-i` で書き込み）。
- 拡張子が `.md` でないファイルを読んだときの警告。
- MIT ライセンス。
