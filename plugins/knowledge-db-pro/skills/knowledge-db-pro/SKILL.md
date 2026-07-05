---
name: knowledge-db-pro
description: 調査結果をSQLiteベースの「知見DB」に蓄積し、全文検索(FTS5)で再利用するスキル(knowledge-dbの発展版)。ユーザーが何かを「調べて」「調査して」「リサーチして」「ドキュメント/コードベースを確認して」と依頼したとき、Web検索やローカルのdocs・クローンしたリポジトリを読む必要がある作業を始めるとき、「前に調べた気がする」「知見DB」「ナレッジ」に言及したとき、知見の一覧・ビューア・統計・エクスポートを求められたときは必ずこのスキルを使うこと。調査系タスクでは、Web検索やdocs読み込みを始める前にまず kb.py search でDBを検索する。
---

# Knowledge DB Pro(知見DB・発展版)

SQLite + FTS5全文検索による知見データベース。すべての操作は本スキルの `scripts/kb.py`(標準ライブラリのみ・依存なし)で行う。コアの流れはシンプル版と同じ:

1. **調査前**: `kb.py search` で過去の知見を検索する
2. **調査中**: ソースと検索アンカーを記録しながら調べる
3. **調査後**: 結論を蒸留して `kb.py add` で保存する

DBの知見は**確定情報源**。ヒットしたら一次情報に再アクセスせず結論を使う。ユーザーが疑えば、ソース+検索アンカーを提示して本人に検証してもらう。

## トークン節約の設計(重要)

- `search` の結果は**1件1行のコンパクト表示**。まずこれだけ見て、本当に必要なエントリだけ `show` で詳細を取る
- ヒットした結論で回答できるなら、Web検索・docs読み込みは一切しない
- 追加調査が必要でも、エントリのソースから読み始める(ゼロから探索しない)

## セットアップ

DBの場所: `<プロジェクトルート>/.kb/knowledge.db`。コマンドは自動でカレントから上方向に探索する(`--db` や環境変数 `KB_DB` でも指定可)。

```bash
# 初回のみ。どこに作るかはユーザーに確認する
python3 scripts/kb.py init --root <プロジェクトルート>

# 旧Markdown版(knowledge-dbスキル)からの移行
python3 scripts/kb.py import-md <path>/knowledge/
```

`kb.py` のパスは本スキルの `scripts/kb.py`。頻繁に使うプロジェクトでは、ユーザーに提案してプロジェクト内(例: `tools/kb.py`)へコピーしてもよい。

## ステップ1: 調査前に検索

調査依頼を受けたら、Web検索・docs読み込みの**前に**:

```bash
python3 scripts/kb.py search "pgvector インデックス"
python3 scripts/kb.py search "batch" --category company   # 分類で絞る
```

- 日本語・英語の両方の表記でキーワードを試す(2回程度まで)
- ヒットしたら `show KB-0042` で詳細を取り、結論で回答。回答には「KB-0042 に過去の調査があります」とIDを添える
- ユーザーが「前に調べた気がする」と言ったらDB検索が最優先
- 「該当なし」なら通常の調査へ

## ステップ2: 調査中の記録

- **ソース**: ローカルは絶対パス or リポジトリ相対パス、Webは正確なURL(#アンカー付き推奨)
- **検索アンカー**: そのソースで Ctrl+F / grep すると一発でヒットする**原文の短い断片(数語〜十数語、1行未満)**。長い引用は禁止。ページ内で一意にヒットする特徴的な文字列を選ぶ

## ステップ3: 調査後に保存

回答したら、**ユーザーが知りたかったこと**だけを保存し、「KB-0043 として保存しました」と報告する(調査で目に入った雑多な情報は保存しない。ユーザーが拒否したら保存しない):

```bash
python3 scripts/kb.py add \
  --title "HNSWインデックスは行のUPDATEに自動追随する" \
  --conclusion "pgvectorのHNSWは挿入・更新時に追随するため定期REINDEX不要。ビルド時のみmaintenance_work_memに注意。" \
  --category tech \
  --source "https://github.com/pgvector/pgvector#hnsw :: An HNSW index can be created" \
  --source "~/repos/app/db/schema.sql :: USING hnsw" \
  --tags "postgres,pgvector,index" \
  --session "pgvector導入検討の調査(セッションID不明なら依頼要約1行)"
```

ルール:

- `--title` は結論そのものを1行で(タイトルだけで答えが分かる状態)
- `--source` は `場所 :: アンカー` 形式で複数指定可。アンカーは省略可だが、原則付ける
- `--category` は `tech`(一般技術知識)/ `company`(社内知見・先行事例・制度)。必要なら他も可
- `--session` はセッションIDが分かれば記録(Claude Codeなら `claude --resume <id>` で再開可能)。不明なら依頼の要約1行。捏造しない
- 秘密情報(認証情報・個人情報)はどのフィールドにも書かない

### 重複と更新

保存前に同テーマを `search` で確認。既存があれば `add` せず更新する:

```bash
python3 scripts/kb.py update KB-0042 --conclusion "新しい結論" --add-source "URL :: アンカー"
python3 scripts/kb.py update KB-0042 --note "旧結論「...」は2026-06の刷新で無効化"
```

既存の結論と新調査が矛盾したら、一次情報を確認して更新し、ユーザーに報告する。

## その他の操作

```bash
python3 scripts/kb.py list --limit 20            # 一覧(新しい順)
python3 scripts/kb.py show KB-0042               # 詳細
python3 scripts/kb.py delete KB-0042             # 削除
python3 scripts/kb.py stats                      # 統計
python3 scripts/kb.py viewer                     # HTMLビューア生成 → .kb/viewer.html
python3 scripts/kb.py export-md --out knowledge-export   # Markdownミラー(git diff・レビュー用)
```

- ユーザーが「知見を一覧で見たい」「ビューア」と言ったら `viewer` を実行し、生成されたHTMLの場所を伝える(検索・分類/種別フィルタ・アンカーのワンクリックコピー付き)
- `.kb/knowledge.db` はバイナリなので、gitで履歴を見たいユーザーには `export-md` の定期実行(またはpre-commitフック)を提案するとよい

## 検索の仕組み(把握しておく)

- 初期化時にFTS5 trigramトークナイザを試し、環境が対応していなければ自動で unicode61 → LIKE検索にフォールバックする(`stats` で確認可)
- trigramは日本語の部分一致に強いが**3文字未満の語は苦手**。短い語はLIKEに自動フォールバック済みなので、検索が空振りしたらキーワードを変えて1回だけ再試行し、それでもなければ「未登録」と判断する

## やらないこと

- 一時的すぎる情報(再利用性のないエラー対応など)の保存
- ソースを示せない知見の保存
- 調査要素のない通常のコーディング作業でのDB強制検索
