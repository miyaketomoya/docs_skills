# 設計リファレンス(knowledge-db-pro)

kb.pyの内部構造。スキーマの変更・拡張・トラブルシュートの際に読む。

## スキーマ

```sql
entries(
  id INTEGER PRIMARY KEY,      -- 表示時は KB-0042 形式
  title TEXT,                  -- 結論1行(見出し)
  conclusion TEXT,             -- 結論の詳細1〜2行
  category TEXT,               -- tech / company / 任意
  tags TEXT,                   -- カンマ区切り
  session TEXT,                -- セッションID or 依頼要約
  note TEXT,                   -- 補足(旧結論の無効化メモなど)
  created_at, updated_at TEXT  -- "YYYY-MM-DD HH:MM"
)
sources(
  id, entry_id → entries.id (ON DELETE CASCADE),
  location TEXT,               -- パス or URL
  source_type TEXT,            -- local / web(URLかどうかで自動判定)
  anchor TEXT                  -- 検索アンカー(原文の短い断片)
)
meta(key, value)               -- fts: trigram / unicode61 / like
entries_fts (FTS5)             -- title, conclusion, tags, note, srcs, entry_id UNINDEXED
```

- FTSは add / update / delete のたびに「該当entry_idの行を削除→再挿入」で同期(トリガー不使用。小規模DB前提の単純設計)
- FTS破損や不整合が疑われる場合: `DROP TABLE entries_fts` してから全エントリを `update`(no-op可)で再同期するか、`export-md` → 新DBに `import-md`

## 検索フロー

1. metaの `fts` が trigram/unicode61 なら FTS MATCH(各語をクォートしてAND、bm25順)
2. trigramモードでは3文字未満の語をFTSクエリから除外
3. FTSが使えない・ヒット0件のときは LIKE検索(全語AND、title/conclusion/tags/note/sources横断、updated_at降順)

## 拡張のアイデア(必要になったら)

- **埋め込み検索**: ローカルで埋め込みモデルが使えるなら `embeddings(entry_id, vector BLOB)` を追加しコサイン類似度検索を実装。数百件規模ではFTSで十分なので、件数が増えて「言い換えでヒットしない」問題が実際に起きてから
- **鮮度管理**: `updated_at` が古い(例: 1年超)エントリを `search` 結果に「⚠古い」と付記する
- **プロジェクト横断**: `KB_DB` を共通の場所(例: `~/.kb/knowledge.db`)に向ければ全プロジェクト共有DBになる。company系はプロジェクト横断が便利なことが多い

## 移行

- Markdown版 → SQLite: `kb.py import-md <knowledge/>`(`## KB-XXXX:` 形式をパース。IDは振り直し)
- SQLite → Markdown: `kb.py export-md`(シンプル版互換に近い形式で書き出し)
