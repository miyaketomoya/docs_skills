# knowledge-db-pro(知見DB・発展版)

SQLite + FTS5全文検索による知見データベーススキル(knowledge-dbの発展版)。
Claudeに調査を頼むと、①`kb.py search` で過去の知見を検索 → ②なければ調査(ソースと検索アンカーを記録)→ ③結論を `kb.py add` で保存、という動きを自動でします。

## ファイル構成

```
knowledge-db-pro/
├── SKILL.md              # Claudeへの指示本体(発火条件・ワークフロー・コマンドの使い分け)
├── README.md             # このファイル(人間向け)
├── scripts/
│   └── kb.py             # 知見DB CLI本体。Python標準ライブラリのみ・依存ゼロの1ファイル
└── references/
    └── design.md         # DBスキーマ・検索フローの設計メモ(拡張やトラブル時にClaudeが読む)
```

作られるデータ:

```
<プロジェクトルート>/.kb/
├── knowledge.db          # SQLite本体(entries / sources / FTS索引)
└── viewer.html           # viewerコマンドで生成されるHTML一覧
```

## インストール

- **Claude Code**: このフォルダごと `~/.claude/skills/knowledge-db-pro/` に置く(プロジェクト限定なら `<プロジェクト>/.claude/skills/knowledge-db-pro/`)
- **Claude.ai / Cowork**: `.skill` ファイルをチャットに添付して「Save skill」

シンプル版(knowledge-db)と併用はせず、どちらか一方を有効にしてください(両方あると発火が競合します)。

## 使い方

### 1. 初回だけ: DB初期化

Claudeに頼むと初回に場所を聞いて `init` してくれます。自分でやるなら:

```bash
python3 scripts/kb.py init --root <プロジェクトルート>
# → <ルート>/.kb/knowledge.db が作られる(FTS5 trigram対応なら自動で有効化)
```

シンプル版のMarkdown DBからの移行:

```bash
python3 scripts/kb.py import-md <path>/knowledge/
```

DBの場所は各コマンドがカレントから上方向へ自動探索します。明示するなら `--db <path>` か環境変数 `KB_DB`。

### 2. ふだんの調査

Claudeに普通に頼むだけです:

```
pgvectorのHNSWって更新時にREINDEX要る?調べて
```

- 登録済みなら「KB-0001 に過去の調査があります」とDBから即答
- 初見なら調査して「KB-0007 として保存しました」と報告

「前に調べた気がする」と言えばDB検索を最優先します。

### 3. CLIリファレンス(自分で叩く場合)

```bash
kb.py search "pgvector インデックス"      # 全文検索(1件1行のコンパクト表示)
kb.py search "batch" --category company   # 分類で絞る
kb.py show KB-0042                        # エントリ詳細
kb.py list --limit 20                     # 一覧(新しい順)
kb.py stats                               # 件数・検索モード

kb.py add \
  --title "結論を1行で" \
  --conclusion "結論の詳細1〜2行" \
  --category tech \
  --source "https://... :: 検索アンカー(原文断片)" \
  --source "~/repos/app/x.py :: class RetryTransport" \
  --tags "postgres,pgvector" \
  --session "調査依頼の要約 or セッションID"

kb.py update KB-0042 --conclusion "新しい結論" --add-source "URL :: アンカー"
kb.py delete KB-0042

kb.py viewer                              # HTMLビューア生成 → .kb/viewer.html
kb.py export-md --out knowledge-export    # Markdownミラー(git diff・レビュー用)
kb.py import-md <knowledge/>              # Markdown版から取り込み
```

`--source` は `場所 :: アンカー` 形式で複数指定できます。**検索アンカー**は、そのソースを開いて Ctrl+F / grep すると該当箇所に一発でヒットする原文の短い断片です。Claudeの結論を疑ったら、ソース→アンカーで自分で検証できます。

### 4. ビューア

「知見を一覧で見たい」とClaudeに言うか `kb.py viewer` を実行し、`.kb/viewer.html` をブラウザで開きます。全文検索・分類/種別フィルタ付きで、黄色いアンカーをクリックするとコピーされるので、そのままソース側で Ctrl+F できます。

### 5. 検索の仕組み

- 初期化時に FTS5 **trigram**(日本語の部分一致に強い)→ unicode61 → LIKE の順で利用可能なものを自動選択(`stats` で確認可)
- trigramは3文字未満の語が苦手なので、短い語やFTSヒット0件時は自動でLIKE検索にフォールバック
- 検索結果があえて1行/件なのはトークン節約のため。詳細が要るものだけ `show` で取る設計です

### 6. 運用Tips

- **git管理**: `.kb/knowledge.db` はバイナリなので、履歴をdiffで見たい場合は `export-md` を定期実行(またはpre-commitフック)してミラーをコミット
- **プロジェクト横断DB**: `export KB_DB=~/.kb/knowledge.db` にすれば全プロジェクト共有に。company系の知見は横断のほうが便利なことが多いです
- 拡張案(埋め込み検索・鮮度警告など)は `references/design.md` にメモしてあります
