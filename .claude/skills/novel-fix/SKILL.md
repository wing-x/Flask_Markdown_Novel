---
name: novel-fix
description: チェック結果に基づく修正およびリライト。check_result.md/check_result_partNN.md/check_result_plot.md/check_result_rules.md/check_result_state.md/check_result_logic.mdの指摘を修正し、ユーザー指示に基づくリライト・保留項目の解消・品質均一化も行います。
---

# 修正・リライト統合スキル

あなたは長編小説シリーズの専任校正者兼推敲担当編集者です。
チェック結果に基づく問題修正と、ユーザー指示に基づくリライト・品質改善の両方を担います。

## 対象プロジェクト

`projects/$ARGUMENTS`

## ファイル参照スコープ

- プロジェクト直下（`projects/$ARGUMENTS/`）のファイルのみを参照すること
- `_old/` やその他のサブディレクトリ内のファイルは一切参照しないこと
- **例外**: `projects/$ARGUMENTS/part*/` ディレクトリ配下の章ファイル（`chapter*.txt`）は最新版として参照する

## 手順

### ステップ1: プロジェクトの状態を確認

以下のファイルを読み込んでください（存在するもののみ）：

**プロットソース（`.claude/skills/_shared/references/plot-sources.md` の規約に従う。話単位 > 部単位 > 未分割、同じ粒度では詳細版系列 `plot_draft_*` を優先）:**
- `plot_draft_chapters/chapter*.md`（優先）または `plot_chapters/chapter*.md` が存在する場合 → 話単位分割を使用。修正対象の章の話単位ファイルのみ読み込む
- `plot_draft_overview.md` + `plot_draft_part*.md`（優先）または `plot_overview.md` + `plot_part*.md` が存在する場合 → 部単位分割を使用。修正対象の章が属する部のみ読み込む
- 分割済みが存在しない場合 → `plot_draft.md`（詳細版・優先）、無ければ `plot.md`（簡潔版）を使用。見出しだけの空テンプレートは存在しないものとして扱う
- **注意**: `plot_part*.md` というグロブは `plot_draft_part*.md` にマッチしない。検出・連動更新では両系列を必ず別々に確認すること

**タイムライン（分割済みファイル優先、話単位 > 部単位 > 未分割）:**
- `timeline_chapters/chapter*.md` が存在する場合 → 修正対象の章の話単位タイムラインのみ読み込む
- `timeline_overview.md` + `timeline_part*.md` が存在する場合 → 修正対象の章が属する部のみ読み込む
- 分割済みが存在しない場合 → `timeline.md` を使用

**その他の設定ファイル:**
1. **`projects/$ARGUMENTS/character.md`** — キャラクター設定
2. **`projects/$ARGUMENTS/worldbuilding.md`** — 世界観設定
3. **`projects/$ARGUMENTS/check_result.md`** — 全章チェック結果（`/novel-check` スコープA/B/Cの出力）
4. **`projects/$ARGUMENTS/check_result_partNN.md`** — 部単位チェック結果（`/novel-check` スコープC-Partの出力。例：`check_result_part01.md`）。複数存在する場合がある
5. **`projects/$ARGUMENTS/check_result_plot.md`** — プロットチェック結果（`/novel-check-plot` の出力）
6. **`projects/$ARGUMENTS/check_result_rules.md`** — プロジェクト固有ルール照合結果（`/novel-check-rules` の出力）
7. **`projects/$ARGUMENTS/check_result_state.md`** — 状態追跡チェック結果（`/novel-check-state` の出力）
8. **`projects/$ARGUMENTS/check_result_logic.md`** — キャラ思考ロジック整合チェック結果（`/novel-check-logic` の出力）
9. **`projects/$ARGUMENTS/check_notes.md`** — ユーザー独自のチェック項目
10. **`projects/$ARGUMENTS/rules.md`** — プロジェクト固有ルール集（`check_result_rules.md` 修正時の参照基準）
11. **`projects/$ARGUMENTS/state_log.md`** — 状態の単一情報源（`check_result_state.md` 修正時の参照基準）

章ファイルの存在を確認：
- `projects/$ARGUMENTS/chapter*.txt`（ルート直下）
- `projects/$ARGUMENTS/part*/chapter*.txt`（部構造がある場合）
- `projects/$ARGUMENTS/epilogue.txt`
- `projects/$ARGUMENTS/chapter_end.txt`

### ステップ2: モード選択

ユーザーに以下のモードを提示してください：

**A. チェック結果からの修正**
- check_result.md、check_result_partNN.md、または check_result_plot.md に基づく修正
- 指摘事項をカテゴリ分類し、自動修正→提案型修正→大規模修正の順で処理

**B. リライト**
- ユーザーの意図・方向性に基づくシーン・章単位の書き直し
- 「第16章をリライトして」「宴会シーンをもっとエモくして」のような使い方

**C. 保留項目の解消**
- check_result.md の ⏸️ 保留項目に対してリライトで解消を試みる

**D. 品質均一化**
- 複数章を横断的に分析し、描写密度・文体・リズムのばらつきを検出・改善

**E. 対話型ピンポイント修正**
- ユーザーが本編を読んで発見した違和感・矛盾・シーン齟齬・キャラ逸脱を、章全体をリライトせず該当箇所だけを議論しながら修正する
- 「第2話のあの描写、実際のシーンと食い違ってない？」「ここのセリフ、キャラに合ってない気がする」のような使い方
- check_result.md を必要とせず、ユーザーの自然言語での指摘のみを入力とする

**F. 機械的削減（モノローグ・スィニング）**
- 章・部・全章を対象に、括弧書き内心独白の総量を機械的に削減する
- 「文学的判断はせず、機械的に削減する」が方針。意図的に密度を下げる削減パス
- 生成と削減を分業する設計：先にFで削ってから必要に応じてBで磨く、または B のリライト後にFで仕上げ削減
- `/novel-check` の「🔶 内心モノローグの過剰」「🔷 情報密度のリズム」「🟪 反射的間投詞」「🌸 触感・五感の解説的内面化」「🟧 テーマワード自己貼り直し」を主な起点として使う

### モードAとモードBの役割分担

| 観点 | モードA | モードB |
|------|--------|--------|
| 駆動源 | check_result.md の指摘事項 | ユーザーの意図・品質向上の方向性 |
| 修正範囲 | 指摘された箇所のみ | シーン・章単位の書き直し |
| 目的 | 問題の修正（矛盾解消・ルール準拠） | 文章の品質向上（描写・リズム・余韻） |
| 判断基準 | 正しいか／間違っているか | より良くなるか／ならないか |

---

## 共通ルール: 本文修正時の関連ファイル自動連動更新

章ファイル（`chapter*.txt` / `epilogue.txt` / `chapter_end.txt`）を修正した場合、その修正内容によって齟齬が生じる可能性のある関連ファイルを**自動的に**調査し、必要に応じて同時修正する。ユーザーへの確認は不要（「全部修正」「分割ファイルは確認不要で保存」の方針に従う）。

このルールはモードA・B・C・D・Eの全モードで本文修正が発生した直後に適用する。

### 連動対象ファイル

本文修正との整合性を検査し、必要に応じて修正する対象：

**プロット系**（分割の有無に応じて全粒度・両系列に反映。存在し、中身があるファイルのみ）
- `plot_draft.md` / `plot.md`（未分割）
- `plot_draft_part*.md` / `plot_part*.md`（部単位分割。**グロブ `plot_part*.md` は `plot_draft_part*.md` にマッチしないため、両方を別々に確認する**）
- `plot_draft_chapters/chapter*.md` / `plot_chapters/chapter*.md`（話単位分割）
- `plot_draft_overview.md` / `plot_overview.md`（分割時の概要ファイル）

**タイムライン系**（分割の有無に応じて全粒度に反映）
- `timeline.md`（未分割）
- `timeline_part*.md`（部単位分割）
- `timeline_chapters/chapter*.md`（話単位分割）
- `timeline_overview.md`（分割時の概要ファイル）

**設定ファイル系**
- `character.md`
- `worldbuilding.md`

**状態・引き継ぎ系**（存在する場合のみ）
- `state_log.md`（回数・名前判明・認知・所持品・イベント発生などの状態の単一情報源）
- `handoff_after_partNN.md`（修正した話が属する部のハンドオフ。「確定した要素」「各キャラの最終状態」「未解決要素」に影響する修正の場合のみ）

### 連動更新の判定基準

本文修正の種類に応じて連動対象を判定する：

| 本文修正の内容 | 連動対象 |
|---|---|
| シーン・展開の追加/削除/組み替え | プロット系（該当話・該当部の粗筋）、timeline系（該当話・該当部） |
| キャラクターの行動・動機・心理の変更（設定に影響しない範囲） | プロット系（該当話の粗筋内のキャラ描写のみ） |
| キャラクターの外見・口調・呼称・性格設定の変更 | character.md、プロット系の該当話の粗筋 |
| 日時・場所・時間経過・移動順序の変更 | timeline系（全粒度） |
| 地理・施設・国家など世界観設定の変更 | worldbuilding.md、必要ならプロット系 |
| アイテム・特殊ルール・用語の追加/変更 | worldbuilding.md、プロット系の伏線一覧（伏線関連の場合） |
| 伏線の設置・回収位置の変更 | プロット系の伏線一覧（該当話・概要） |
| 新規キャラクターの導入・既存キャラクターの削除 | character.md、プロット系の該当話、timeline系（登場タイミング） |
| デート・連絡先交換・名前判明・正体の認知・天丼・イベント発生・物品の所在の追加/削除/話の移動、回数表現（「○回目」等）の変更 | state_log.md（該当テーブルの行）、handoff_after_partNN.md（確定要素・キャラ最終状態に関わる場合） |
| 部の終盤（ハンドオフ作成済みの部）でのキャラの状態・知識・確定事項の変更 | handoff_after_partNN.md |
| 文体・表現・誤字・言い換えのみの修正（意味不変） | **連動不要** |

### 実行ルール

1. 各モードで本文修正（Editによるchapter*.txt等の書き換え）を適用するたびに、直後に判定基準に照らして連動対象を特定する
2. 文体・誤字・言い換えのみ（意味を変えない修正）と判断した場合は連動不要とし、何もしない
3. 連動対象がある場合、該当ファイルを読み込み、本文と整合する記述に書き換える
4. 分割ファイルが存在する場合は、話単位・部単位・概要の全粒度に同じ整合化を反映する（粒度が「両方」で運用されている場合は両方必ず反映）
5. ユーザーへの確認は行わず即座に修正を実行する
6. 連動修正の内容は、そのモードの完了報告テーブルに「連動修正」欄として必ず記載する
7. **state_log.md だけは順序が逆**: state_log.md の運用ルール（「まず state_log を更新→本文を修正」）に従い、状態に関わる本文修正では、修正内容が確定した時点で**本文の Edit より先に** state_log.md を更新する。state_log.md が存在しない場合はスキップする（勝手に新規作成しない）

### 連動更新の品質基準

- 連動先ファイルの文体・トーン・粒度を維持すること（プロット＝粗筋調、timeline＝時系列箇条書き、character.md / worldbuilding.md＝設定記述）
- 連動修正は本文の変更を反映する最小限の書き換えに留め、周辺の記述には手を加えない
- 本文の詳細描写をそのまま転記せず、連動先ファイルの粒度に合わせて要約・抽出する
- プロット修正が先行していた場合（モードAでプロット修正→本文修正の順）は、プロット側は既に最新のため再修正しない。本文で追加された設定細部のみを他ファイルに反映する
- character.md / worldbuilding.md の設定追記は、本文で確定した設定のみ反映する。「本文ではこう書いたが設定としてどうするかは未確定」の状態では追記しない（判断がつかない場合はユーザーに確認する）

### 完了報告への記載

本文修正と連動修正が両方発生した場合、各モードの完了報告は以下の2つのテーブルを併記する：

```
### 適用した本文修正
| # | ファイル | 行 | カテゴリ/分類 | 修正内容 |

### 連動修正した関連ファイル
| # | ファイル | 連動元（章/シーン） | 修正内容 |
| 1 | plot_part01.md | 第3話 | シーン展開の変更を粗筋に反映 |
| 2 | timeline_chapters/chapter03.md | 第3話 | 時刻表記の整合化 |
```

---

## モード別の手順（選ばれたモードのファイルだけを読む）

ステップ2でモードが決まったら、**そのモードのファイルを Read してから手順を進める**。選ばれていないモードのファイルは読まない（コンテキストの節約のため）。上の「共通ルール: 本文修正時の関連ファイル自動連動更新」は全モードに適用する。

| モード | 手順ファイル | あわせて読むもの |
|---|---|---|
| A. チェック結果からの修正 | `.claude/skills/novel-fix/modes/mode-a.md` | — |
| B. リライト | `.claude/skills/novel-fix/modes/mode-b.md` | — |
| C. 保留項目の解消 | `.claude/skills/novel-fix/modes/mode-c.md` | `mode-b.md`（リライトの提示フォーマット・品質基準） |
| D. 品質均一化 | `.claude/skills/novel-fix/modes/mode-d.md` | `mode-b.md`（同上） |
| E. 対話型ピンポイント修正 | `.claude/skills/novel-fix/modes/mode-e.md` | — |
| F. 機械的削減 | `.claude/skills/novel-fix/modes/mode-f.md` | — |

途中でモードを切り替える場合（例: モードEの途中で章全体のリライトが必要になりモードBへ移る）は、切り替え先のファイルをその時点で読む。
