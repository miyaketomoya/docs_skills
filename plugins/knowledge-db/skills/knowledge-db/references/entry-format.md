# エントリ形式リファレンス(実例集)

SKILL.md本体の形式に迷ったとき、境界ケースの判断に使う実例集。

## 実例1: ローカルのコードベース調査(tech)

クローンしたリポジトリを調査したケース。パスはリポジトリルートからの相対パス+コミットやブランチのヒントがあると強い。

```markdown
## KB-0101: リトライ処理は httpx のトランスポート層で実装されている
- 結論: このコードベースのHTTPリトライは各API呼び出しではなく `RetryTransport` に集約されている。リトライ回数を変えるならここ1箇所。
- ソース: ~/repos/acme-api/src/client/transport.py (local, main@2026-07)
- 検索アンカー: `class RetryTransport(httpx.BaseTransport)`
- 調査日: 2026-07-05 / 更新: -
- 会話: 「リトライ回数どこで設定してるか調べて」
- タグ: acme-api, httpx, retry
```

## 実例2: 会社の先行事例(company)

```markdown
## KB-0102: 社内のバッチ基盤は Step Functions ではなく ECS Scheduled Task が標準
- 結論: 2025年のプラットフォームチームの決定で、新規バッチはECS Scheduled Taskに統一。Step Functionsは複数サービスをまたぐワークフローのみ許可。
- ソース: ~/repos/platform-docs/adr/0034-batch-standard.md (local)
- 検索アンカー: `ECS Scheduled Task を標準とする`
- 調査日: 2026-07-05 / 更新: -
- 会話: 新規バッチ設計の事前調査
- タグ: adr, batch, ecs
```

## 実例3: Webドキュメント + 複数ソース

```markdown
## KB-0103: Next.js の Server Actions はデフォルトで POST のみ受け付ける
- 結論: Server ActionsはPOST固定でGETでは呼べない。CSRF対策としてOrigin/Hostヘッダ比較が組み込み。
- ソース: https://nextjs.org/docs/app/building-your-application/data-fetching/server-actions-and-mutations#security (web)
- ソース: https://github.com/vercel/next.js/discussions/49010 (web, 補足)
- 検索アンカー: `Server Actions can only be invoked`
- 調査日: 2026-07-05 / 更新: 2026-07-20
- 会話: フォーム実装方式の調査
- タグ: nextjs, server-actions, security
```

## 実例4: 更新されたエントリ

結論が変わったら新規IDを振らず、その場で書き換える。旧結論を残したい場合のみ末尾に1行メモ。

```markdown
## KB-0050: モノレポのCIはaffectedベースで部分実行される
- 結論: 2026-06のCI刷新以降、`nx affected` で変更パッケージのみテスト実行。全実行は夜間のみ。
- ソース: ~/repos/mono/.github/workflows/ci.yml (local)
- 検索アンカー: `nx affected --target=test`
- 調査日: 2026-03-11 / 更新: 2026-07-05
- 会話: CI遅い問題の調査 → 6月刷新後に再調査で更新
- タグ: ci, nx, monorepo
- メモ: 旧結論「全パッケージ常時実行」は2026-06のCI刷新で無効化
```

## 検索アンカーの選び方

良いアンカーの条件: そのページ/ファイル内で**一意にヒット**し、**変更されにくい**原文断片。

| 悪い例 | 理由 | 良い例 |
|---|---|---|
| `the` `import` | ありふれていて大量ヒット | `class RetryTransport(httpx.BaseTransport)` |
| 3段落まるごと引用 | 長すぎる(引用は1行未満・十数語まで) | 段落先頭の特徴的な1フレーズ |
| `42行目` だけ | 行番号はずれる | 行番号 + アンカー併記 |
| 自分で要約した文 | 原文でないのでヒットしない | 原文をそのままコピーした断片 |

## 保存する/しないの判断

| 保存する | 保存しない |
|---|---|
| ライブラリ・APIの仕様の確定事項 | 今回のタイポの修正内容 |
| コードベースの構造・設計判断の所在 | 一時的なエラーの場当たり対応 |
| 社内標準・制度・先行事例の結論 | ソースを示せない伝聞 |
| 「また調べそう」と直感するもの | 5秒でググり直せる自明なこと |
