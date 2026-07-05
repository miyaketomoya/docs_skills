#!/usr/bin/env bash
# plugins/*/skills/ 配下のスキルから dist/*.skill (zip) を再生成する
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DIST="$REPO_ROOT/dist"
mkdir -p "$DIST"

find "$REPO_ROOT/plugins" -name SKILL.md -path '*/skills/*' | sort | while IFS= read -r skill_md; do
  skill_dir="$(dirname "$skill_md")"
  name="$(basename "$skill_dir")"
  out="$DIST/$name.skill"
  rm -f "$out"
  (cd "$(dirname "$skill_dir")" && zip -r -q -X "$out" "$name" -x '*.DS_Store')
  echo "✓ $out"
done

echo "完了: dist/ を更新しました。"
