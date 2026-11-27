# _shared — 複数スキル共通リファレンス

このディレクトリは**スキルではない**。`novel-write` / `novel-check` / `novel-fix` などの既存スキルから参照される共通リファレンス・テンプレート置き場。

## 基本思想

> **「入れる情報を増やすより、入れない情報を選ぶ」**

Claude に全プロットと全設定を渡して書かせるのではなく、必要最小限の情報だけを渡して執筆精度を最大化する。具体的には「該当話のプロット節だけを読む（話単位分割）」「前の部は本文ではなくハンドオフで引き継ぐ」ことでコンテキストを絞る。詳細版プロットに含まれる設計メモ (「読者への効果」「伏線メモ」「設計意図」) は執筆意図の参照情報として読んでよいが、本文に転記してはならない（`references/plot-sources.md` 3節）。

## 構成

```
_shared/
├── README.md                             (このファイル)
├── references/
│   ├── style-rules.md                    (汎用スタイルルール・具体例付き)
│   ├── forbidden-patterns.md             (禁止語彙・禁止パターン集)
│   ├── monologue-guidelines.md           (内心モノローグの書き方)
│   ├── dialogue-guidelines.md            (台詞の書き方)
│   ├── consistency-checklist.md          (整合性チェック項目・汎用版)
│   ├── prose-benchmarks.md               (文章密度の実例集)
│   └── plot-sources.md                   (プロットファイルの役割・優先順位・見出し規約)
├── scripts/
│   └── text_metrics.py                   (本文の機械計測。style-rules.md の定量ルール一覧で判定)
└── templates/
    ├── writing-contract.md               (部単位の執筆契約テンプレ)
    ├── handoff-document.md               (部間ハンドオフテンプレ)
    ├── rules.md                          (作品固有ルール集テンプレ)
    └── state_log.md                      (状態ログテンプレ)
```

## どのスキルから参照されるか

| ファイル | 参照元スキル | 参照タイミング |
|---|---|---|
| `references/style-rules.md` | novel-write / novel-check / novel-fix | 本文生成時・事後チェック時・修正時 |
| `references/forbidden-patterns.md` | novel-write / novel-check / novel-fix | 同上 |
| `references/monologue-guidelines.md` | novel-write / novel-check | 内心描写を書く/チェックするとき |
| `references/dialogue-guidelines.md` | novel-write / novel-check | 台詞を書く/チェックするとき |
| `references/consistency-checklist.md` | novel-check / novel-check-plot | 整合性チェック時 |
| `references/prose-benchmarks.md` | novel-write / novel-check / novel-fix | 本文生成時・チェック時・削減時 |
| `references/plot-sources.md` | プロットを読む全スキル | ステップ1のプロットソース決定時・プロット書き出し時 |
| `scripts/text_metrics.py` | novel-write / novel-check / novel-fix (モードF) / novel-critique | 章の保存後の検証・チェック時の件数計測（数える項目は目視で数えない） |
| `templates/writing-contract.md` | novel-plot (モードG) → novel-write が参照 | 部単位プロット完成時 |
| `templates/handoff-document.md` | novel-plot (モードH) が生成 → novel-write / novel-fix が参照 | 部の執筆完了時に生成、次の部の執筆開始時に参照 |
| `templates/rules.md` | novel-new-project が生成 → novel-check-rules / novel-write / novel-check / novel-fix が参照 | プロジェクト作成時 |
| `templates/state_log.md` | novel-new-project が生成 → novel-write が参照・追記、novel-check-state が照合、novel-fix が連動更新 | プロジェクト作成時 |

## 数値ルールの一元化

内心の個数・台詞の長さ・読点の数などの上限値は、`references/style-rules.md` の「0. 定量ルール一覧」だけに書く。各スキルの本文には数値を書き写さず、IDとキー（例: F-1 `monologues_per_chapter`）で参照する。`scripts/text_metrics.py` も同じ表を読み込むため、表を直せばスキルとスクリプトの両方に反映される。作品ごとの調整は `projects/{作品名}/rules.md` の「定量ルールの上書き」で行う。

## スキル本体の分割（モード別ファイル）

モードが互いに排他的な大型スキルは、SKILL.md に「状態確認・モード選択・共通ルール」だけを残し、各モードの手順を同じスキルのディレクトリ内に分けている。選ばれたモードのファイルだけを読むことで、使わないモードの説明でコンテキストを消費しない。

| スキル | 分割先 |
|---|---|
| novel-fix | `novel-fix/modes/mode-a.md`〜`mode-f.md` |
| novel-plot | `novel-plot/modes/mode-e.md`〜`mode-h.md`、`modes/auto-generate.md`（ステップ6）、`references/output-formats.md` |
| novel-write | `novel-write/modes/mode-b.md` / `mode-d.md` / `mode-e.md` / `parallel.md`（並行執筆） |

## 作品固有ルールとの関係

ここに置くのは**完全に汎用な**ルール (日本語 Web 小説全般に通用するもの)。作品固有の追加ルールは各プロジェクトの `projects/{作品名}/style_notes.md` や `check_notes.md` 等に書き、スキル側で合成して使う。
