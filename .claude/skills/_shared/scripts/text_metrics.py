#!/usr/bin/env python3
"""本文メトリクス計測スクリプト

章ファイル（chapter*.txt / epilogue.txt / chapter_end.txt）を機械的に計測し、
style-rules.md「0. 定量ルール一覧」の上限と照合した結果を出力する。

- 上限値はこのスクリプトに持たせない。style-rules.md の表（数値の正本）から読み込む
- プロジェクトの rules.md に「定量ルールの上書き」セクションがあれば、そちらを優先する
- 判定は「上限超過（違反）」と「要確認（機械判定だけでは確定できないもの）」に分ける

使い方:
    python .claude/skills/_shared/scripts/text_metrics.py --project projects/作品名
    python .claude/skills/_shared/scripts/text_metrics.py projects/作品名/part01/chapter03.txt
    python .claude/skills/_shared/scripts/text_metrics.py --project projects/作品名 --part 2
    python .claude/skills/_shared/scripts/text_metrics.py --project projects/作品名 --format json

オプション:
    --project DIR   プロジェクトディレクトリ。章ファイルを自動収集し、DIR/rules.md を上書きとして読む
    --part N        --project 指定時、partNN 配下だけを対象にする（複数指定可）
    --rules FILE    上書きに使う rules.md を明示する
    --format md|json  出力形式（既定: md）
    --max-items N   詳細リストで1項目あたりに表示する件数（既定: 8。0で全件）
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
STYLE_RULES = SCRIPT_DIR.parent / "references" / "style-rules.md"

# 判定に使うキー（style-rules.md の表のキー列と一致させる）
KNOWN_KEYS = {
    "monologue_chars",
    "interjections_per_chapter",
    "dialogue_chars",
    "commas_per_sentence",
    "ellipsis_per_paragraph",
    "past_ending_run",
    "past_ending_ratio",
    "teita_per_paragraph",
    "monologues_per_chapter",
    "monologue_run",
    "te_ga_tomaru_per_part",
    "te_ga_tomaru_total",
    "iki_wo_nomu_per_part",
    "iki_wo_nomu_total",
    "shinzou_per_part",
    "mimi_ga_akai_per_part",
    "dash_transitions_per_chapter",
}

# 演出予算（G-1）の検出パターン
PHRASES = {
    "te_ga_tomaru": ("「手が止まる」系", re.compile(r"手[がを]止[まめ]")),
    "iki_wo_nomu": ("「息を呑む」系", re.compile(r"息を(?:呑|の)[んむみ]")),
    "shinzou": ("「心臓が跳ねる/鳴る」系", re.compile(r"心臓が(?:跳|はね|鳴)")),
    "mimi_ga_akai": ("「耳が赤くなる」系", re.compile(r"耳(?:たぶ)?(?:が|まで)(?:赤|真っ赤)")),
}

KIZUITE_RE = re.compile(r"(?:は|も)(?:まだ|何も)?(?:気[づ付]いていない|知らない|知る由もない)[。…—]*$")
META_WA_RE = re.compile(r"第[0-9０-９一二三四五六七八九十百千]+[話章]")
NUMERAL_RE = re.compile(r"[0-9０-９]")
MARKDOWN_RE = re.compile(r"^(?:#{1,6}\s|\*\*|[-*]\s|>\s|```)|\*\*")
SENT_SPLIT_RE = re.compile(r"(?<=[。！？!?])")
TRAIL_RE = re.compile(r"[。！？!?…—―、，,\s　」』）)]+$")
BRACKET_SEG_RE = re.compile(r"「[^」]*」|『[^』]*』|（[^）]*）")
TEITA_RE = re.compile(r"[てで]いた")


# ---------------------------------------------------------------- 上限の読み込み

def load_limits() -> tuple[dict[str, int], list[str]]:
    """style-rules.md の定量ルール一覧から上限と反射的間投詞の対象語を読む"""
    text = STYLE_RULES.read_text(encoding="utf-8")
    m = re.search(r"<!-- metrics-table:begin -->(.*?)<!-- metrics-table:end -->", text, re.S)
    if not m:
        sys.exit(f"エラー: {STYLE_RULES} に定量ルール一覧（metrics-table）が見つかりません")
    block = m.group(1)
    limits: dict[str, int] = {}
    for line in block.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 3:
            continue
        key = cells[1].strip("`")
        if key in KNOWN_KEYS and re.fullmatch(r"\d+", cells[2]):
            limits[key] = int(cells[2])
    interjections: list[str] = []
    for line in block.splitlines():
        if "反射的間投詞の対象語" in line:
            interjections = re.findall(r"`([^`]+)`", line)
    missing = KNOWN_KEYS - limits.keys()
    if missing:
        sys.exit("エラー: style-rules.md の定量ルール一覧にキーがありません: " + ", ".join(sorted(missing)))
    return limits, interjections


def apply_overrides(rules_path: Path, limits: dict[str, int], interjections: list[str]) -> list[str]:
    """rules.md の上書きを反映する。反映した内容の説明を返す"""
    notes: list[str] = []
    if not rules_path or not rules_path.is_file():
        return notes
    text = rules_path.read_text(encoding="utf-8")

    # 1) 「定量ルールの上書き」セクションの表（| `キー` | 上限 | 備考 |）
    sec = re.search(r"^##\s*定量ルールの上書き.*?$(.*?)(?=^##\s|\Z)", text, re.S | re.M)
    if sec:
        for line in sec.group(1).splitlines():
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) < 2:
                continue
            key = cells[0].strip("`")
            val = re.match(r"\d+", cells[1])
            if key in KNOWN_KEYS and val:
                limits[key] = int(val.group())
                notes.append(f"{key}={val.group()}")

    # 2) 旧形式「反射的間投詞の上限」セクション（対象語リストと「1章あたり（全体合計）」行）
    sec = re.search(r"^##\s*反射的間投詞の上限.*?$(.*?)(?=^##\s|\Z)", text, re.S | re.M)
    if sec:
        body = sec.group(1)
        words = re.findall(r"「(（[^」]+）)」", body)
        if words:
            interjections[:] = words
            notes.append(f"反射的間投詞の対象語={len(words)}語")
        row = re.search(r"1章あたり[^|]*\|\s*(\d+)", body)
        if row and "interjections_per_chapter" not in [n.split("=")[0] for n in notes]:
            limits["interjections_per_chapter"] = int(row.group(1))
            notes.append(f"interjections_per_chapter={row.group(1)}（旧形式）")
    return notes


# ---------------------------------------------------------------- 計測

@dataclass
class Item:
    rule: str          # 例: "F-1"
    kind: str          # "違反" or "要確認"
    message: str
    lines: list[str] = field(default_factory=list)


@dataclass
class FileResult:
    path: str
    part: str
    chars: int = 0
    monologues: int = 0
    interjections: int = 0
    narr_sentences: int = 0
    past_ratio: float = 0.0
    max_past_run: int = 0
    phrases: dict[str, int] = field(default_factory=dict)
    items: list[Item] = field(default_factory=list)


def excerpt(s: str, n: int = 36) -> str:
    s = s.strip().replace("　", "")
    return s if len(s) <= n else s[:n] + "…"


def extract_group(s: str, start: int, open_c: str, close_c: str) -> tuple[str, bool]:
    """s[start] が開き括弧のとき、対応する閉じ括弧までの中身を返す（入れ子対応）"""
    depth = 0
    for i in range(start, len(s)):
        if s[i] == open_c:
            depth += 1
        elif s[i] == close_c:
            depth -= 1
            if depth == 0:
                return s[start + 1:i], True
    return s[start + 1:], False


def analyze(path: Path, base: Path, limits: dict[str, int], interjections: list[str]) -> FileResult:
    raw = path.read_text(encoding="utf-8")
    lines = raw.splitlines()
    rel = path.relative_to(base).as_posix() if base in path.parents or path == base else path.as_posix()
    part = path.parent.name if re.fullmatch(r"part\d+", path.parent.name) else "（部なし）"
    r = FileResult(path=rel, part=part, chars=len(raw))

    # 題名行（1行目が「第N話」等で始まる、または短い1行目）
    title_idx = 0 if lines and (META_WA_RE.match(lines[0].strip()) or len(lines[0].strip()) <= 40) else -1

    def kind_of(line: str) -> str:
        s = line.lstrip(" 　")
        if not s:
            return "blank"
        if s[0] in "「『":
            return "dialogue"
        if s[0] in "（(":
            return "monologue"
        return "narration"

    kinds = [kind_of(l) for l in lines]

    long_mono, long_dia, interj, comma_over, ellipsis_over, teita_over = [], [], [], [], [], []
    numerals, metas, markdown, symbols, indent, kizuite, dashes = [], [], [], [], [], [], []
    past_runs: list[tuple[int, int, int]] = []  # (開始行, 終了行, 長さ)
    mono_runs: list[tuple[int, int]] = []
    phrase_hits = {k: [] for k in PHRASES}
    past_total = sent_total = 0
    run_len = run_start = 0
    mono_run = mono_start = 0
    in_mono = False
    mono_buf = ""
    mono_line = 0

    def close_past_run(end_line: int) -> None:
        nonlocal run_len, run_start
        if run_len > limits["past_ending_run"]:
            past_runs.append((run_start, end_line, run_len))
        run_len = 0

    def close_mono_run(end_line: int) -> None:
        nonlocal mono_run
        if mono_run > limits["monologue_run"]:
            mono_runs.append((mono_start, end_line))
        mono_run = 0

    for idx, line in enumerate(lines):
        no = idx + 1
        k = kinds[idx]
        s = line.lstrip(" 　")
        is_title = idx == title_idx

        # --- 内心モノローグ（複数行にまたがる場合を含む）
        if in_mono:
            mono_buf += s
            if "）" in s:
                in_mono = False
                if len(mono_buf) > limits["monologue_chars"]:
                    long_mono.append(f"L{mono_line}（{len(mono_buf)}字）{excerpt(mono_buf)}")
            mono_run += 1
            continue
        if k == "monologue":
            r.monologues += 1
            content, closed = extract_group(s, 0, s[0], "）" if s[0] == "（" else ")")
            whole = s.strip()
            if whole in interjections:
                interj.append(f"L{no} {whole}")
            if closed:
                if len(content) > limits["monologue_chars"]:
                    long_mono.append(f"L{no}（{len(content)}字）{excerpt(content)}")
            else:
                in_mono, mono_buf, mono_line = True, content, no
            if mono_run == 0:
                mono_start = no
            mono_run += 1
            close_past_run(no - 1)
            continue
        close_mono_run(no - 1)

        if k == "blank":
            close_past_run(no - 1)
            continue

        # --- 全行共通のチェック
        if not is_title:
            if NUMERAL_RE.search(s):
                numerals.append(f"L{no} {excerpt(s)}")
            for mm in META_WA_RE.finditer(s):
                metas.append(f"L{no}「{mm.group()}」 {excerpt(s)}")
            if "読者" in s:
                metas.append(f"L{no}「読者」 {excerpt(s)}")
        if MARKDOWN_RE.search(s):
            markdown.append(f"L{no} {excerpt(s)}")
        for run in re.findall(r"…+", s):
            if len(run) % 2 == 1:
                symbols.append(f"L{no} 三点リーダーが奇数個（{len(run)}個） {excerpt(s)}")
                break
        if "・・・" in s or "..." in s:
            symbols.append(f"L{no} 「・・・」「...」 {excerpt(s)}")
        for run in re.findall(r"[—―]+", s):
            if len(run) == 1 or "―" in run:
                symbols.append(f"L{no} ダッシュが「——」2つ連続でない {excerpt(s)}")
                break
        if s.count("……") > limits["ellipsis_per_paragraph"]:
            ellipsis_over.append(f"L{no}（{s.count('……')}回） {excerpt(s)}")
        for key, (_, rx) in PHRASES.items():
            if rx.search(s):
                phrase_hits[key].append(f"L{no} {excerpt(s)}")

        # --- 台詞
        if k == "dialogue":
            close_past_run(no - 1)
            pos = 0
            while True:
                starts = [p for p in (s.find("「", pos), s.find("『", pos)) if p >= 0]
                if not starts:
                    break
                st = min(starts)
                close_c = "」" if s[st] == "「" else "』"
                content, _ = extract_group(s, st, s[st], close_c)
                if len(content) > limits["dialogue_chars"]:
                    long_dia.append(f"L{no}（{len(content)}字）{excerpt(content)}")
                pos = st + len(content) + 2
            continue

        # --- 地の文
        if is_title:
            continue
        if not line.startswith("　"):
            indent.append(f"L{no} {excerpt(s)}")
        prev_blank = idx == 0 or kinds[idx - 1] == "blank" or (idx - 1) == title_idx
        if s.startswith("——") and prev_blank and len(s) <= 40:
            dashes.append(f"L{no} {excerpt(s)}")
        if KIZUITE_RE.search(s):
            kizuite.append(f"L{no} {excerpt(s)}")
        if len(TEITA_RE.findall(s)) > limits["teita_per_paragraph"]:
            teita_over.append(f"L{no}（{len(TEITA_RE.findall(s))}回） {excerpt(s)}")
        for sent in filter(None, (x.strip() for x in SENT_SPLIT_RE.split(s))):
            core = TRAIL_RE.sub("", sent)
            if not core:
                continue
            sent_total += 1
            commas = BRACKET_SEG_RE.sub("", sent).count("、")
            if commas > limits["commas_per_sentence"]:
                comma_over.append(f"L{no}（{commas}個） {excerpt(sent)}")
            if core.endswith("た"):
                past_total += 1
                if run_len == 0:
                    run_start = no
                run_len += 1
                r.max_past_run = max(r.max_past_run, run_len)
            else:
                close_past_run(no)

    close_past_run(len(lines))
    close_mono_run(len(lines))

    # 重複行（連続する同一行）と、同一段落の再出現
    dup_consec, dup_any, seen = [], [], {}
    for idx, line in enumerate(lines):
        s = line.strip()
        if not s:
            continue
        if idx > 0 and s == lines[idx - 1].strip():
            dup_consec.append(f"L{idx + 1} {excerpt(s)}")
        if len(s) >= 20:
            if s in seen:
                dup_any.append(f"L{idx + 1}（初出 L{seen[s]}） {excerpt(s)}")
            else:
                seen[s] = idx + 1

    r.interjections = len(interj)
    r.narr_sentences = sent_total
    r.past_ratio = (past_total / sent_total * 100) if sent_total else 0.0
    r.phrases = {k: len(v) for k, v in phrase_hits.items()}

    add = r.items.append
    if r.monologues > limits["monologues_per_chapter"]:
        add(Item("F-1", "違反", f"内心モノローグが {r.monologues} 個（上限 {limits['monologues_per_chapter']}）"))
    if mono_runs:
        add(Item("F-2", "違反", f"内心モノローグが {limits['monologue_run'] + 1} 行以上連続（{len(mono_runs)} 箇所）",
                 [f"L{a}〜L{b}" for a, b in mono_runs]))
    if long_mono:
        add(Item("A-1", "違反", f"{limits['monologue_chars']}字を超える内心モノローグ（{len(long_mono)} 件）", long_mono))
    if len(interj) > limits["interjections_per_chapter"]:
        add(Item("A-8", "違反", f"反射的間投詞が {len(interj)} 回（上限 {limits['interjections_per_chapter']}。コメディの軽いツッコミは除外可）", interj))
    if long_dia:
        add(Item("B-1", "違反", f"{limits['dialogue_chars']}字を超える台詞（{len(long_dia)} 件）", long_dia))
    if comma_over:
        add(Item("C-4", "違反", f"読点が {limits['commas_per_sentence'] + 1} 個以上の地の文（{len(comma_over)} 文。C-4 の「残してよい場面」に当たるものは除外）", comma_over))
    if ellipsis_over:
        add(Item("C-5", "違反", f"三点リーダーが1段落に {limits['ellipsis_per_paragraph'] + 1} 回以上（{len(ellipsis_over)} 段落）", ellipsis_over))
    if past_runs:
        add(Item("E-1", "違反", f"過去形の文末が {limits['past_ending_run'] + 1} 文以上連続（{len(past_runs)} 箇所）",
                 [f"L{a}〜L{b}（{n}文）" for a, b, n in past_runs]))
    if sent_total and r.past_ratio > limits["past_ending_ratio"]:
        add(Item("E-2", "違反", f"地の文の過去形系文末の比率が {r.past_ratio:.0f}%（上限 {limits['past_ending_ratio']}%）"))
    if teita_over:
        add(Item("E-2", "違反", f"「〜ていた」が1段落に {limits['teita_per_paragraph'] + 1} 回以上（{len(teita_over)} 段落）", teita_over))
    if len(dashes) > limits["dash_transitions_per_chapter"]:
        add(Item("G-3", "違反", f"ダッシュ「——」で始まる場面転換が {len(dashes)} 回（上限 {limits['dash_transitions_per_chapter']}）", dashes))
    if kizuite:
        add(Item("G-1", "要確認", f"「〇〇は気づいていない/知らない」系の締めの候補（{len(kizuite)} 件。上限0回）", kizuite))
    if dup_consec:
        add(Item("重複", "違反", f"同じ行が連続している（コピペミスの疑い・{len(dup_consec)} 件）", dup_consec))
    if dup_any:
        add(Item("重複", "要確認", f"同じ段落が章内で再出現（{len(dup_any)} 件。意図的な反復なら問題なし）", dup_any))
    if markdown:
        add(Item("書式", "違反", f"マークダウン記法の混入（{len(markdown)} 件）", markdown))
    if metas:
        add(Item("メタ", "要確認", f"本文中の「第N話/第N章」「読者」（{len(metas)} 件。メタ記述なら違反）", metas))
    if numerals:
        add(Item("書式", "要確認", f"算用数字を含む行（{len(numerals)} 件。看板・POP等の描写以外は漢数字に）", numerals))
    if symbols:
        add(Item("書式", "要確認", f"記号の表記（{len(symbols)} 件。三点リーダーは「……」、ダッシュは「——」）", symbols))
    if indent:
        add(Item("書式", "要確認", f"全角スペースで字下げされていない地の文（{len(indent)} 件）", indent))
    return r


# ---------------------------------------------------------------- 収集・集計・出力

def chapter_sort_key(p: Path):
    part = re.search(r"part(\d+)", p.parent.name)
    num = re.search(r"chapter(\d+)", p.name)
    tail = {"chapter_end.txt": 1, "epilogue.txt": 2}.get(p.name, 0)
    part_no = int(part.group(1)) if part else (10**6 if tail else 0)  # 結末・エピローグは最後
    return (part_no, tail, int(num.group(1)) if num else 0, p.name)


def collect(paths: list[Path], parts: list[int] | None) -> list[Path]:
    files: list[Path] = []
    for p in paths:
        if p.is_file():
            files.append(p)
            continue
        for f in p.rglob("*.txt"):
            if any(seg.startswith("_") for seg in f.relative_to(p).parts[:-1]):
                continue  # _old/ などは対象外
            if re.fullmatch(r"chapter\d+\.txt|chapter_end\.txt|epilogue\.txt", f.name):
                files.append(f)
    if parts:
        names = {f"part{n:02d}" for n in parts}
        files = [f for f in files if f.parent.name in names]
    return sorted(set(files), key=chapter_sort_key)


def aggregate(results: list[FileResult], limits: dict[str, int], whole: bool) -> list[Item]:
    """部ごと・全編の演出予算（G-1）を集計する。whole=False のときは全編の上限判定を行わない"""
    items: list[Item] = []
    by_part: dict[str, dict[str, int]] = {}
    for r in results:
        bucket = by_part.setdefault(r.part, {k: 0 for k in PHRASES})
        for k, v in r.phrases.items():
            bucket[k] += v
    per_part = {"te_ga_tomaru": "te_ga_tomaru_per_part", "iki_wo_nomu": "iki_wo_nomu_per_part",
                "shinzou": "shinzou_per_part", "mimi_ga_akai": "mimi_ga_akai_per_part"}
    for part, counts in by_part.items():
        for k, key in per_part.items():
            if counts[k] > limits[key]:
                kind = "要確認" if k in ("shinzou", "mimi_ga_akai") else "違反"
                note = "（上限はキャラごと。誰の反応かは目視で確認）" if kind == "要確認" else ""
                items.append(Item("G-1", kind, f"{part}: {PHRASES[k][0]}が {counts[k]} 回（1部の上限 {limits[key]}）{note}"))
    if not whole:
        return items
    for k, key in (("te_ga_tomaru", "te_ga_tomaru_total"), ("iki_wo_nomu", "iki_wo_nomu_total")):
        total = sum(c[k] for c in by_part.values())
        if total > limits[key]:
            items.append(Item("G-1", "違反", f"全編: {PHRASES[k][0]}が {total} 回（全編の上限 {limits[key]}）"))
    return items


def render_md(results: list[FileResult], agg: list[Item], notes: list[str], max_items: int) -> str:
    out = ["# 本文メトリクス（text_metrics.py）", ""]
    out.append(f"- 基準: `{STYLE_RULES.relative_to(SCRIPT_DIR.parent.parent.parent.parent).as_posix()}` の定量ルール一覧")
    out.append(f"- rules.md による上書き: {', '.join(notes) if notes else 'なし'}")
    out.append(f"- 対象: {len(results)} ファイル / 合計 {sum(r.chars for r in results):,} 字")
    out.append("")
    out.append("## サマリー")
    out.append("")
    out.append("| ファイル | 文字数 | （ ） | 間投詞 | 過去形率 | 最長過去連続 | 違反 | 要確認 |")
    out.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    for r in results:
        v = sum(1 for i in r.items if i.kind == "違反")
        c = sum(1 for i in r.items if i.kind == "要確認")
        out.append(f"| {r.path} | {r.chars:,} | {r.monologues} | {r.interjections} | {r.past_ratio:.0f}% | {r.max_past_run} | {v} | {c} |")
    out.append("")
    out.append("## 部・全編の集計（G-1 演出予算）")
    out.append("")
    if agg:
        out += [f"- [{i.rule}] {i.kind}: {i.message}" for i in agg]
    else:
        out.append("- 上限超過なし")
    out.append("")
    out.append("## 詳細")
    for r in results:
        if not r.items:
            continue
        out.append("")
        out.append(f"### {r.path}")
        for it in r.items:
            out.append(f"- [{it.rule}] {it.kind}: {it.message}")
            shown = it.lines if max_items == 0 else it.lines[:max_items]
            out += [f"  - {x}" for x in shown]
            if len(it.lines) > len(shown):
                out.append(f"  - ほか {len(it.lines) - len(shown)} 件")
    if all(not r.items for r in results):
        out.append("")
        out.append("- 全ファイルで違反・要確認なし")
    out.append("")
    out.append("> 機械判定の限界: コメディシーンの例外（A-8）、意図的な演出（C-4 の残してよい読点、G-3 の効果的な転換）、")
    out.append("> キャラ別の上限（G-1 心臓・耳）は判定できない。最終判断は本文を読んで行うこと。")
    return "\n".join(out)


def main() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass
    ap = argparse.ArgumentParser(description="章ファイルを style-rules.md の定量ルールで計測する")
    ap.add_argument("paths", nargs="*", type=Path, help="章ファイルまたはディレクトリ")
    ap.add_argument("--project", type=Path, help="プロジェクトディレクトリ（章ファイルを自動収集し rules.md を読む）")
    ap.add_argument("--part", type=int, action="append", help="--project 指定時に対象とする部番号（複数可）")
    ap.add_argument("--rules", type=Path, help="上書きに使う rules.md")
    ap.add_argument("--format", choices=["md", "json"], default="md")
    ap.add_argument("--max-items", type=int, default=8)
    args = ap.parse_args()

    targets = list(args.paths)
    if args.project:
        targets.append(args.project)
    if not targets:
        ap.error("章ファイル・ディレクトリ、または --project を指定してください")
    rules_path = args.rules or (args.project / "rules.md" if args.project else None)

    limits, interjections = load_limits()
    notes = apply_overrides(rules_path, limits, interjections) if rules_path else []
    files = collect(targets, args.part)
    if not files:
        sys.exit("エラー: 対象の章ファイルが見つかりません")
    base = args.project.resolve() if args.project else Path.cwd().resolve()
    results = [analyze(f.resolve(), base, limits, interjections) for f in files]
    # 全編判定は「--project のみ指定・部の絞り込みなし」のときだけ行う
    agg = aggregate(results, limits, whole=bool(args.project) and not args.part and not args.paths)

    if args.format == "json":
        print(json.dumps({
            "limits": limits,
            "interjections": interjections,
            "overrides": notes,
            "files": [{**{k: v for k, v in r.__dict__.items() if k != "items"},
                       "items": [i.__dict__ for i in r.items]} for r in results],
            "aggregate": [i.__dict__ for i in agg],
        }, ensure_ascii=False, indent=2))
    else:
        print(render_md(results, agg, notes, args.max_items))


if __name__ == "__main__":
    main()
