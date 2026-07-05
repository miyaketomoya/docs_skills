# docs_skills

ドキュメント作成・レビューと調査知見の蓄積を支援する **Claude Code / Claude.ai 用スキル集** です。

| スキル | 何をするか |
|---|---|
| [adr-author](plugins/adr-toolkit/skills/adr-author/SKILL.md) | インタビュー形式で対話しながら、論理整合性の取れたADRを一緒に書き上げる |
| [adr-review](plugins/adr-toolkit/skills/adr-review/SKILL.md) | ADRのWhy-Chain・トレーサビリティを機械的に検証し、重要度付きレビューレポートを作成 |
| [hallucination-check](plugins/hallucination-check/skills/hallucination-check/SKILL.md) | 文書中の「根拠が明らかでない事実の主張」を検出し、仕分けして裏取りレポートを作成 |
| [knowledge-db](plugins/knowledge-db/skills/knowledge-db/SKILL.md) | 調査結果をMarkdownベースの知見DBに蓄積・検索(シンプル版) |
| [knowledge-db-pro](plugins/knowledge-db-pro/skills/knowledge-db-pro/SKILL.md) | 調査結果をSQLite + FTS5全文検索の知見DBに蓄積・検索(発展版) |

> **注意**: `knowledge-db` と `knowledge-db-pro` は発火条件が競合するため、**どちらか一方だけ**をインストールしてください。

## インストール

### 方法1: Claude Code プラグインとして(推奨)

このリポジトリはプラグインマーケットプレイスになっています。Claude Code内で:

```
/plugin marketplace add miyaketomoya/docs_skills
```

続けて使いたいプラグインをインストール:

```
/plugin install adr-toolkit@docs-skills
/plugin install hallucination-check@docs-skills
/plugin install knowledge-db@docs-skills        # または knowledge-db-pro(どちらか一方)
```

アップデートは `/plugin marketplace update docs-skills`、管理は `/plugin` メニューからできます。

### 方法2: スキルフォルダを手動コピー

プラグイン機能を使わない場合は、clone してスキルフォルダを `~/.claude/skills/` に置くだけでも動きます:

```bash
git clone git@github.com:miyaketomoya/docs_skills.git
cd docs_skills
./install.sh                     # 対話式: 入れるスキルを選んでコピー
```

または手動で:

```bash
cp -R plugins/adr-toolkit/skills/adr-author ~/.claude/skills/
```

プロジェクト限定にしたい場合はコピー先を `<プロジェクト>/.claude/skills/` にしてください。

### 方法3: Claude.ai / Cowork

[`dist/`](dist/) にある `.skill` ファイルをチャットに添付して「Save skill」してください。

## 各スキルの紹介

### adr-author — ADR共同執筆(インタビュー形式)

「ADRを書きたい」「この技術選定をドキュメントにまとめたい」と言うと発火します。いきなり文章を書かず、まずインタビューで論理を固めるのが特徴です:

1. **Why-Chain**(目的の遡行): 根本課題 → なぜ問題か → 本ADRのスコープ、の連鎖を完成させる。「手段Xをどう実現するか」型の依頼には「Xを採用する決定はどこでされたか?」まで遡ります
2. **課題の列挙と Must/Want 分類**
3. **DecisionDriver の導出**(すべての課題がDDに拾われているかの孤児チェック付き)
4. **DD×選択肢の評価マトリクス**を対話的に埋め、マトリクスから機械的に結論を導く
5. テンプレートに沿って執筆 → **adr-review の観点でセルフレビュー**してから提出

書きかけのADRを渡して「続きを埋めたい」という使い方もできます。

### adr-review — ADR論理整合性レビュー

ADRや意思決定ドキュメントを渡して「レビューして」と言うと発火します。「全体的によく書けています」という印象論を排除するため、判定前に中間成果物の作成を強制しているのが特徴です:

- **Why-Chain分析**: レベルスキップ(一段上の決定が正当化されていない)、ソリューション起点、曖昧課題の検出
- **トレーサビリティ検証**: 「課題×DecisionDriver」「DD×選択肢」の2つのマトリクスを必ず作成し、孤児DD・孤児課題・マトリクスと矛盾するOutcomeを機械的に検出
- 指摘は Critical / Major / Minor の重要度付きで、必ず該当箇所を引用

### hallucination-check — 根拠なき主張の検出と仕分け

「ファクトチェックして」「AIに書かせた部分が混ざっているので検証したい」と言うと発火します。

- 数値・外部技術事実・比較・因果・将来断定・ソース付き主張を全件抽出してリスト化
- ユーザーが「A: 根拠を説明できる / B: ソースが怪しかった / C: 根拠がなかった」に仕分け
- 裏取りが必要な項目を、具体的な確認方法と「誤りだった場合に結論が変わるか」の影響度付きでレポート

adr-review が「論理の繋がり」を見るのに対し、こちらは「事実の正しさ」を見ます。併用可能です。

### knowledge-db / knowledge-db-pro — 調査知見の蓄積

「調べて」と頼むと自動で発火し、調査のたびに同じことを調べ直すのを防ぎます:

1. **調査前**: 知見DBを検索し、過去の調査があれば「KB-0042 に過去の調査があります」と即答(Web検索なし)
2. **調査中**: ソースと**検索アンカー**(ソース内で Ctrl+F すると一発でヒットする原文断片)を記録
3. **調査後**: 結論を1〜2行に蒸留して保存

Claudeの結論を疑ったら、ソース+検索アンカーで自分で一次情報を検証できる設計です。HTMLビューア付き([サンプル](examples/viewer-sample.html))。

| | knowledge-db(シンプル版) | knowledge-db-pro(発展版) |
|---|---|---|
| 保存形式 | Markdown(`knowledge/`) | SQLite(`.kb/knowledge.db`) |
| 検索 | grep | FTS5全文検索(trigram、日本語対応) |
| git履歴 | そのままdiffで追える | `export-md` でMarkdownミラーを出力 |
| 向いている規模 | 〜数十件 | 数百件〜 |
| 依存 | なし | なし(Python標準ライブラリのみ) |

まずシンプル版で始めて、件数が増えたら `kb.py import-md` で発展版に移行できます。

## リポジトリ構成

```
docs_skills/
├── .claude-plugin/marketplace.json   # プラグインマーケットプレイス定義
├── plugins/
│   ├── adr-toolkit/                  # adr-author + adr-review
│   ├── hallucination-check/
│   ├── knowledge-db/
│   └── knowledge-db-pro/
│       ├── .claude-plugin/plugin.json
│       └── skills/<skill-name>/SKILL.md  # スキル本体
├── dist/                             # Claude.ai用 .skill パッケージ
├── examples/viewer-sample.html       # 知見DBビューアのサンプル
├── install.sh                        # 手動インストール用スクリプト
└── scripts/build_dist.sh             # スキル編集後に dist/ の .skill を再生成
```

## スキルを編集したら

`plugins/*/skills/` 配下が唯一のソースです。編集後、Claude.ai用パッケージを更新するには:

```bash
./scripts/build_dist.sh   # plugins/ から dist/*.skill を再生成
```
