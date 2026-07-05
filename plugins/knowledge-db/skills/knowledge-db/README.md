# knowledge-db(知見DB・シンプル版)

調査のたびに同じことを調べ直さないための、Markdownベースの知見データベーススキル。
Claudeに何かを「調べて」と頼むと、①まず過去の知見を検索 → ②なければ調査(ソースと検索アンカーを記録)→ ③結論を1〜2行に蒸留して保存、という動きを自動でします。

## ファイル構成

```
knowledge-db/
├── SKILL.md                    # Claudeへの指示本体(発火条件・ワークフロー・保存形式)
├── README.md                   # このファイル(人間向け)
├── scripts/
│   └── kb_viewer.py            # 知見一覧のHTMLビューアを生成するスクリプト(依存なし)
└── references/
    └── entry-format.md         # エントリ形式の実例集(Claudeが迷ったとき読む)
```

## インストール

- **Claude Code**: このフォルダごと `~/.claude/skills/knowledge-db/` に置く(プロジェクト限定なら `<プロジェクト>/.claude/skills/knowledge-db/`)
- **Claude.ai / Cowork**: `.skill` ファイルをチャットに添付して「Save skill」

## 使い方

### 1. 初回だけ: DBの場所を指定

初めて調査を頼んだとき、Claudeが「知見DBをどこに作りますか?」と聞いてくるので場所を答えます。先回りして指定してもOK:

```
知見DBは ./knowledge に作って。それでpgvectorのHNSWの仕様を調べて
```

すると以下が作られます:

```
knowledge/
├── INDEX.md      # 全知見の1行索引
├── tech/         # 技術的な知見(ライブラリ仕様、コードの挙動など)
└── company/      # 会社の知見(先行事例、社内標準、制度など)
```

### 2. ふだんの調査

普通に頼むだけです。スキルが勝手に発火します:

```
Next.jsのServer Actionsの制約を調べて
```

- 過去に調べていれば「KB-0003 に過去の調査があります」とDBから即答(Web検索・docs読み込みなし)
- 初見なら調査して回答し、「KB-0012 として保存しました」と報告

「前に調べた気がするんだけど」と言えば、DB検索を最優先でやります。

### 3. 知見の中身(エントリ形式)

各エントリはこの形式で `tech/`・`company/` 配下のトピック別mdに溜まります:

```markdown
## KB-0042: HNSWインデックスは行のUPDATEに自動追随する
- 結論: 挿入・更新時にインデックスも更新されるため定期REINDEX不要。
- ソース: https://github.com/pgvector/pgvector#hnsw (web)
- 検索アンカー: `An HNSW index can be created`
- 調査日: 2026-07-05 / 更新: -
- 会話: pgvector導入検討の調査
- タグ: postgres, pgvector, index
```

**検索アンカー**が肝で、ソースを開いて Ctrl+F(ローカルなら grep)にそのまま貼ると該当箇所に一発で飛べます。Claudeの結論を疑ったら、自分でソース→アンカーで検証できます。

### 4. ビューア

「知見を一覧で見たい」とClaudeに言うか、自分で実行:

```bash
python3 scripts/kb_viewer.py ./knowledge
# → ./knowledge/viewer.html が生成される。ブラウザで開くだけ
```

全文検索・分類(tech/company)/種別(local/web)フィルタ・アンカーのワンクリックコピー付き。

### 5. その他の運用

- **保存したくないとき**: 「これは保存しないで」と言えば保存しません
- **修正したいとき**: mdファイルなので直接編集してOK(INDEX.mdの該当行も直す)。Claudeに「KB-0042の結論を直して」でもOK
- **git管理**: `knowledge/` をコミットすれば知見の履歴がdiffで追えます

## 発展版への移行

件数が増えて検索性を上げたくなったら、発展版 **knowledge-db-pro**(SQLite + 全文検索)へ `import-md` コマンドで移行できます。
