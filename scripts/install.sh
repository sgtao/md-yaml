#!/usr/bin/env bash
# =============================================================================
# install.sh — md-yaml のスキル（skills/md-yaml）を、各ツールのスキルのフォルダへ入れる・外す。
#              または、スキルの ZIP を作る（--zip）
#
# 入るのは LLM に使い方を伝える文書（SKILL.md）だけ。md-yaml コマンドは入れない
# （入れ方は README.md の「入れ方と起動」）。
#
# 対象のツール（--target）と、配置先:
#   claude       ~/.claude/skills          / <dir>/.claude/skills
#   agents       ~/.agents/skills          / <dir>/.agents/skills     （別名 codex・gemini）
#   copilot      ~/.copilot/skills         / <dir>/.github/skills
#   antigravity  ~/.gemini/config/skills   / <dir>/.agents/skills
#   all          claude・agents・antigravity の各配置先（同じ場所には 1 回だけ入れる）
#
# 配置先の md-yaml フォルダは入れ直し、ほかのスキルには触らない。md-yaml スキルの SKILL.md がないフォルダと、
# 複製元そのものは、消さずに止まる。
#
# Usage:
#   bash scripts/install.sh --scope user                          # 既定は --target claude
#   bash scripts/install.sh --target all --scope project --project-dir ~/work/app
#   bash scripts/install.sh --target copilot --scope user
#   bash scripts/install.sh --dir /path/to/skills                 # 任意の配置先へ（単一の --target と使う。all とは使えない）
#   bash scripts/install.sh --scope user --uninstall              # 同じ指定の配置先から、md-yaml だけ消す
#   bash scripts/install.sh --scope user --dry-run                # 何も書かず、行う操作だけ表示する
#   bash scripts/install.sh --zip                                 # md-yaml.zip を dist/ に作る
#   bash scripts/install.sh --zip --out /path/to/dir [--dry-run]  # 作る場所を指定する。--zip は配置（--target・--scope など）と併用できない
#   bash scripts/install.sh --list-targets
#
# ZIP は、Claude.ai・Claude Desktop の「スキルをアップロード」用（ZIP の直下はスキルのフォルダ 1 つ）。
# __pycache__・.pyc・.DS_Store は入れない。
#
# 確認は、対象の一覧を出してから 1 回だけ聞く。-y / --yes で聞かずに実行する。
# 環境変数 CLAUDE_SKILLS_DIR を設定すると、claude の --scope user の配置先を上書きする。
# =============================================================================
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SRC="${REPO}/skills"
SKILLS="md-yaml"

TARGET="claude"
SCOPE="user"
PROJECT_DIR=""
DEST_OVERRIDE=""
MODE="install"   # install | uninstall | zip
UNINSTALL=0
ZIP_OUT=""
INSTALL_OPTS=""  # --zip と併用できない指定（--target など）を使ったか
DRY_RUN=0
ASSUME_YES=0

usage() {
  # 先頭のコメント（set -euo の手前まで）を、罫線と shebang を除いて出す
  sed -n '1,/^set -euo/p' "$0" | grep -v '^#!' | grep -v '^set -euo' | grep -v '^# ====' | sed 's/^# \{0,1\}//'
}

die() { echo "[ERROR] $*" >&2; exit 1; }

# オプションの値があるか（--scope だけ、のように値を省くと、黙って止まらずに伝える）
need_value() {
  [ -n "${2:-}" ] || die "$1 には値が必要です（--help を見る）"
}

list_targets() {
  cat <<'EOT'
ツール        スコープ   配置先
claude        user       ${CLAUDE_SKILLS_DIR:-$HOME/.claude/skills}
claude        project    <--project-dir>/.claude/skills（既定はカレントディレクトリ）
agents        user       ~/.agents/skills        （別名: codex・gemini）
agents        project    <--project-dir>/.agents/skills
copilot       user       ~/.copilot/skills
copilot       project    <--project-dir>/.github/skills
antigravity   user       ~/.gemini/config/skills
antigravity   project    <--project-dir>/.agents/skills
all           （claude・agents・antigravity の配置先を、同じ場所は 1 回だけ）
（--dir <path> で任意の配置先を直接指定できる。単一の --target と組み合わせる。all とは組み合わせられない）
EOT
}

# 1 つのツールと、1 つのスコープの配置先を、改行で区切って返す
dests_for() {
  local tool="$1" scope="$2" base
  case "$scope" in
    user)
      case "$tool" in
        claude)      printf '%s\n' "${CLAUDE_SKILLS_DIR:-$HOME/.claude/skills}" ;;
        agents)      printf '%s\n' "$HOME/.agents/skills" ;;
        copilot)     printf '%s\n' "$HOME/.copilot/skills" ;;
        antigravity) printf '%s\n' "$HOME/.gemini/config/skills" ;;
      esac ;;
    project)
      base="${PROJECT_DIR:-$PWD}"
      [ -d "$base" ] || die "--project-dir が見つからない: ${base}"
      base="${base%/}"
      case "$tool" in
        claude)      printf '%s\n' "${base}/.claude/skills" ;;
        agents)      printf '%s\n' "${base}/.agents/skills" ;;
        copilot)     printf '%s\n' "${base}/.github/skills" ;;
        antigravity) printf '%s\n' "${base}/.agents/skills" ;;
      esac ;;
  esac
}

# 指定のツール（all は 3 つ）の配置先を、重ならないように並べる
resolve_dests() {
  local tools d out="" t
  case "$TARGET" in
    all) tools="claude agents antigravity" ;;
    *)   tools="$TARGET" ;;
  esac
  for t in $tools; do
    while IFS= read -r d; do
      [ -n "$d" ] || continue
      case "
${out}
" in
        *"	${d}
"*) ;;             # 同じ場所は 1 回だけ（最初のツールで入れる）
        *) out="${out}${t}	${d}
" ;;
      esac
    done <<EOT
$(dests_for "$t" "$SCOPE")
EOT
  done
  printf '%s' "$out"
}

while [ $# -gt 0 ]; do
  case "$1" in
    -t|--target)     need_value "$1" "${2:-}"; TARGET="$2"; INSTALL_OPTS="${INSTALL_OPTS} $1"; shift 2 ;;
    --scope)         need_value "$1" "${2:-}"; SCOPE="$2"; INSTALL_OPTS="${INSTALL_OPTS} $1"; shift 2 ;;
    --project-dir)   need_value "$1" "${2:-}"; PROJECT_DIR="$2"; INSTALL_OPTS="${INSTALL_OPTS} $1"; shift 2 ;;
    --dir)           need_value "$1" "${2:-}"; DEST_OVERRIDE="$2"; INSTALL_OPTS="${INSTALL_OPTS} $1"; shift 2 ;;
    --uninstall)     UNINSTALL=1; INSTALL_OPTS="${INSTALL_OPTS} $1"; shift ;;
    --zip)           MODE="zip"; shift ;;
    --out)           need_value "$1" "${2:-}"; ZIP_OUT="$2"; shift 2 ;;
    --dry-run)       DRY_RUN=1; shift ;;
    --list-targets)  list_targets; exit 0 ;;
    -y|--yes)        ASSUME_YES=1; shift ;;
    -h|--help)       usage; exit 0 ;;
    *) die "不明なオプション: $1（--help を見る）" ;;
  esac
done


# ---- --zip：スキルの ZIP を作る（配置はしない） ------------------------------------
if [ -n "$ZIP_OUT" ] && [ "$MODE" != "zip" ]; then
  die "--out は --zip と一緒に使う"
fi
if [ "$MODE" = "zip" ]; then
  [ -z "$INSTALL_OPTS" ] || die "--zip は配置のオプション（${INSTALL_OPTS# }）と併用できない"
  OUT="${ZIP_OUT:-${REPO}/dist}"
  for s in $SKILLS; do
    [ -f "${SRC}/${s}/SKILL.md" ] || die "複製元が見つからない: ${SRC}/${s}（skills/ の中身が足りない）"
  done
  command -v zip >/dev/null 2>&1 || die "zip コマンドが見つからない"
  echo "モード: zip$( [ "$DRY_RUN" -eq 1 ] && echo '（dry-run）')"
  echo "出力先: ${OUT}"
  [ "$DRY_RUN" -eq 1 ] || mkdir -p "$OUT"
  OUT_ABS="$( [ -d "$OUT" ] && cd "$OUT" && pwd || echo "$OUT" )"
  for s in $SKILLS; do
    if [ "$DRY_RUN" -eq 1 ]; then
      echo "[DRY-RUN] ${OUT}/${s}.zip（${SRC}/${s}）"
    else
      rm -f "${OUT_ABS}/${s}.zip"
      (cd "$SRC" && zip -q -r -X "${OUT_ABS}/${s}.zip" "$s" -x '*/__pycache__/*' '*.pyc' '*/.DS_Store' '.DS_Store') \
        || die "ZIP を作れなかった: ${s}"
      echo "[OK] ZIP を作りました: ${OUT_ABS}/${s}.zip"
    fi
  done
  [ "$DRY_RUN" -eq 1 ] && echo "dry-run のため、何も変えていません。"
  exit 0
fi
[ "$UNINSTALL" -eq 1 ] && MODE="uninstall"

# 別名を正規の名前にそろえる
case "$TARGET" in
  codex|gemini) TARGET="agents" ;;
esac
case "$TARGET" in
  claude|agents|copilot|antigravity|all) ;;
  *) die "未対応のツール: ${TARGET}（claude・agents（codex・gemini）・copilot・antigravity・all のどれか）" ;;
esac
case "$SCOPE" in
  user|project) ;;
  *) die "不明なスコープ: ${SCOPE}（user か project）" ;;
esac

# --dir は単一のツールとだけ組み合わせられる（all とは、配置先が複数になるので組み合わせない）
if [ -n "$DEST_OVERRIDE" ] && [ "$TARGET" = "all" ]; then
  die "--dir は --target all と組み合わせられない（配置先を 1 か所に決めて、単一の --target と使う）"
fi

# 配置先を決める（--dir があれば 1 か所だけ）
if [ -n "$DEST_OVERRIDE" ]; then
  DESTS="${TARGET}	${DEST_OVERRIDE}
"
else
  DESTS="$(resolve_dests)"
fi
# 配置先だけの一覧（1 行 1 つ。ツールは DESTS の先頭の列）
DEST_LIST="$(printf '%s' "$DESTS" | cut -f2)"

in_dests() {
  case "
${DEST_LIST}
" in
    *"
$1
"*) return 0 ;;
  esac
  return 1
}

# どのツールにも、同じスキルを入れる
skills_for() {
  echo "$SKILLS"
}

source_of() {
  echo "${SRC}/$1"
}

has_skill() {
  local s
  for s in $SKILLS; do
    [ -e "$1/$s" ] && return 0
  done
  return 1
}

# Copilot CLI は .claude/skills と .agents/skills の両方を読む。プロジェクトで両方に md-yaml が入ると
# 同じスキルが二重に見えるので、入れる前に警告する（入れる操作の対象にした場合と、すでにある場合）
warn_overlap() {
  [ "$MODE" = "install" ] && [ "$SCOPE" = "project" ] && [ -z "$DEST_OVERRIDE" ] || return 0
  local base c a c_on=0 a_on=0
  base="${PROJECT_DIR:-$PWD}"; base="${base%/}"
  c="${base}/.claude/skills"; a="${base}/.agents/skills"
  if in_dests "$c" || has_skill "$c"; then c_on=1; fi
  if in_dests "$a" || has_skill "$a"; then a_on=1; fi
  if [ "$c_on" -eq 1 ] && [ "$a_on" -eq 1 ]; then
    echo "[WARN] ${c} と ${a} の両方に md-yaml スキルが入ります。Copilot CLI は両方を読むので、同じスキルが二重に見えることがあります。どちらか一方にしてください。" >&2
  fi
}
warn_overlap

# 消してよいのは、このスキルのフォルダかリンクだけ。clone した md-yaml の親フォルダや、複製元を
# 配置先に指定しても消さないように、何かをする前に、すべての配置先を確かめる
check_dest() {
  local p="$1/$2"
  if [ -L "$p" ] || [ ! -e "$p" ]; then return 0; fi
  if [ "$p" -ef "$(source_of "$2")" ]; then die "配置先が複製元と同じ: ${p}"; fi
  if ! grep -q "^name: $2\$" "$p/SKILL.md" 2>/dev/null; then
    die "$2 スキルの SKILL.md がないフォルダは消さない: ${p}"
  fi
}
while IFS= read -r d; do
  [ -n "$d" ] || continue
  for s in $SKILLS; do check_dest "$d" "$s"; done
done <<EOT
${DEST_LIST}
EOT

# 対象の一覧を出す
echo "モード: ${MODE}$( [ "$DRY_RUN" -eq 1 ] && echo '（dry-run）')"
while IFS= read -r d; do
  [ -n "$d" ] || continue
  echo "配置先: ${d}"
done <<EOT
${DEST_LIST}
EOT
for s in $(printf '%s\n' "$DESTS" | while IFS="	" read -r t _; do skills_for "$t"; done | tr ' ' '\n' | awk '!seen[$0]++'); do
  if [ "$MODE" = "install" ]; then
    echo "  入れる: ${s}"
  else
    echo "  消す:   ${s}（あれば）"
  fi
done

# 確認（dry-run と -y のときは聞かない）
if [ "$DRY_RUN" -eq 0 ] && [ "$ASSUME_YES" -eq 0 ]; then
  printf "実行しますか？ [y/N] "
  read -r answer || answer=""
  case "$answer" in
    y|Y) ;;
    *) echo "中止しました。"; exit 0 ;;
  esac
fi

run() {
  # 1 つの操作を実行する。dry-run のときは表示だけ
  if [ "$DRY_RUN" -eq 1 ]; then
    echo "[DRY-RUN] $*"
  else
    "$@"
  fi
}

if [ "$MODE" = "install" ]; then
  for s in $SKILLS; do
    [ -f "${SRC}/${s}/SKILL.md" ] || die "複製元が見つからない: ${SRC}/${s}（skills/ の中身が足りない）"
  done
fi

while IFS="	" read -r TOOL DEST; do
  [ -n "$DEST" ] || continue
  if [ "$MODE" = "install" ]; then
    run mkdir -p "$DEST"
    for s in $(skills_for "$TOOL"); do
      run rm -rf "${DEST}/${s}"
      run cp -R "$(source_of "$s")" "${DEST}/${s}"
      [ "$DRY_RUN" -eq 1 ] || echo "[OK] 入れました: ${s} → ${DEST}"
    done
  else
    for s in $(skills_for "$TOOL"); do
      if [ -e "${DEST}/${s}" ]; then
        run rm -rf "${DEST}/${s}"
        [ "$DRY_RUN" -eq 1 ] || echo "[OK] 消しました: ${s} ← ${DEST}"
      fi
    done
  fi
done <<EOT
${DESTS}
EOT

if [ "$MODE" = "install" ] && [ "$DRY_RUN" -eq 0 ] && ! command -v md-yaml >/dev/null 2>&1; then
  echo "[INFO] md-yaml コマンドが見つかりません。入れ方は README.md の「入れ方と起動」を見てください。"
fi
[ "$DRY_RUN" -eq 1 ] && echo "dry-run のため、何も変えていません。"
exit 0
