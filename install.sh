#!/usr/bin/env bash
# docs_skills のスキルを ~/.claude/skills/ (またはプロジェクトの .claude/skills/) にコピーする
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

DEST="${1:-$HOME/.claude/skills}"
mkdir -p "$DEST"

echo "インストール先: $DEST"
echo "(プロジェクト限定にする場合: ./install.sh <プロジェクト>/.claude/skills)"
echo

# 利用可能なスキル一覧
skills=()
while IFS= read -r skill_md; do
  skills+=("$(dirname "$skill_md")")
done < <(find "$REPO_ROOT/plugins" -name SKILL.md -path '*/skills/*' | sort)

echo "インストールするスキルを選んでください(スペース区切りで複数可、a で全部):"
for i in "${!skills[@]}"; do
  echo "  [$((i + 1))] $(basename "${skills[$i]}")"
done
echo "  ※ knowledge-db と knowledge-db-pro は併用不可。どちらか一方にしてください。"
read -rp "> " answer

selected=()
if [[ "$answer" == "a" || "$answer" == "A" ]]; then
  selected=("${skills[@]}")
else
  for n in $answer; do
    idx=$((n - 1))
    if [[ $idx -ge 0 && $idx -lt ${#skills[@]} ]]; then
      selected+=("${skills[$idx]}")
    else
      echo "無効な番号をスキップ: $n"
    fi
  done
fi

if [[ ${#selected[@]} -eq 0 ]]; then
  echo "何も選択されませんでした。終了します。"
  exit 1
fi

# knowledge-db 併用チェック
names=" $(for s in "${selected[@]}"; do basename "$s"; done | tr '\n' ' ')"
if [[ "$names" == *" knowledge-db "* && "$names" == *" knowledge-db-pro "* ]]; then
  echo "エラー: knowledge-db と knowledge-db-pro は併用できません。どちらか一方を選んでください。"
  exit 1
fi

for s in "${selected[@]}"; do
  name="$(basename "$s")"
  rm -rf "${DEST:?}/$name"
  cp -R "$s" "$DEST/$name"
  echo "✓ $name -> $DEST/$name"
done

echo
echo "完了。Claude Code を再起動(または新しいセッションを開始)すると有効になります。"
