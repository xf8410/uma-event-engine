#!/usr/bin/env python3
"""用逐句对话顺序核对日服 Wiki 奖励候选，写对齐表（不改候选原表）。

对齐键：story_id + 事件标题 + 选项前对话（prompt）+ 选项文字 + 顺序位置
（block_index/prompt_index/choice_index）。
规则：
  - 选项文字与 story 选项逐字相同且唯一 -> aligned_text
  - (上)/(中)/(下) 且事件只有一个多选选项点 -> aligned_position
  - (選択肢なし) 且事件无多选选项点 -> aligned_no_choice
  - 截图不明（choice_known=0）：列出全部可能位置并列保留，
    status=screenshot_unknown（无多选点时 aligned_no_choice）
  - 多义（多个多选点/同文多处）-> ambiguous_*，每个可能位置一行并列，不合并
  - 找不到 -> unaligned_*，一行记录原因
冲突候选（confidence=conflict）原样保留，只标对齐位置，不合并奖励。
输出新表 reward_alignment(candidate_rowid, story_id, status, block_index,
  clip_index, prompt_index, choice_index, choice_jp_aligned, prompt_speaker_jp,
  prompt_jp, title_match, detail)
"""
import json, sqlite3
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data/event_engine.sqlite"
POS_LABEL = {"(上)": 0, "(中)": 1, "(下)": 2}


def main():
    db = sqlite3.connect(DB)
    db.row_factory = sqlite3.Row
    # 只重建本工具生成的对齐表，候选原表与旧表不动
    db.execute("DROP TABLE IF EXISTS reward_alignment")
    db.execute("""CREATE TABLE reward_alignment(
        candidate_rowid INT, story_id INT, status TEXT, block_index INT,
        clip_index INT, prompt_index INT, choice_index INT,
        choice_jp_aligned TEXT, prompt_speaker_jp TEXT, prompt_jp TEXT,
        title_match INT, detail TEXT,
        PRIMARY KEY(candidate_rowid, status, block_index, clip_index, choice_index))""")
    db.execute("CREATE INDEX IF NOT EXISTS idx_reward_alignment_story ON reward_alignment(story_id)")

    titles = {r["story_id"]: r["title_jp"] for r in
              db.execute("SELECT story_id, title_jp FROM story_cdn_events")}
    # story_id -> 选项点列表（剧情顺序），每点含选项
    prompts = {}
    for r in db.execute("""SELECT story_id, block_index, clip_index, prompt_index,
        speaker_jp, text_jp FROM story_lines WHERE is_choice_prompt=1
        ORDER BY story_id, prompt_index"""):
        prompts.setdefault(r["story_id"], []).append(
            {**dict(r), "choices": []})
    by_key = {(p["story_id"], p["block_index"], p["clip_index"]): p
              for ps in prompts.values() for p in ps}
    for r in db.execute("""SELECT story_id, block_index, clip_index, choice_index,
        choice_jp, difference_type, next_block FROM story_line_choices
        ORDER BY story_id, prompt_index, choice_index"""):
        p = by_key.get((r["story_id"], r["block_index"], r["clip_index"]))
        if p:
            p["choices"].append(dict(r))

    cands = list(db.execute("SELECT rowid, * FROM event_reward_candidates"))
    out_rows, status_count = [], Counter()
    aligned_candidates = 0

    def emit(cand, status, pos=None, detail=""):
        title_match = 1 if titles.get(cand["story_id"]) == cand["title_jp"] else 0
        if pos is None:
            out_rows.append((cand["rowid"], cand["story_id"], status, -1, -1, -1, -1,
                             "", "", "", title_match, detail))
        else:
            p, ch = pos
            out_rows.append((cand["rowid"], cand["story_id"], status,
                             p["block_index"], p["clip_index"], p["prompt_index"],
                             ch["choice_index"] if ch else -1,
                             ch["choice_jp"] if ch else "",
                             p["speaker_jp"], p["text_jp"], title_match, detail))
        status_count[status] += 1

    for cand in cands:
        ps = prompts.get(cand["story_id"], [])
        # 真玩家选项 = DifferenceType=0 多选且各选项 next_block 不同（真分支）；
        # dt 1/2 及同 next_block 的 dt0 多选是语气变体（ぞ/よ、君/ちゃん版），不算选项。
        # 性别变体重复出现的同一选项点（选项文+next_block 全同）合并为一个逻辑选项点。
        for p in ps:
            p["dt0"] = [ch for ch in p["choices"] if ch["difference_type"] == 0]
        multi, seen_sig = [], set()
        for p in ps:
            if len(p["dt0"]) >= 2 and len({ch["next_block"] for ch in p["dt0"]}) >= 2:
                sig = tuple((ch["choice_jp"], ch["next_block"]) for ch in p["dt0"])
                if sig in seen_sig:
                    continue
                seen_sig.add(sig)
                multi.append(p)
        choice_jp = (cand["choice_jp"] or "").strip()

        if not cand["choice_known"]:
            # 截图不明：用顺序位置核对，全部可能位置并列，不猜选上/选下
            if not multi:
                emit(cand, "aligned_no_choice", detail="截图不明，事件无多选选项点")
                aligned_candidates += 1
            else:
                for p in multi:
                    for ch in p["dt0"]:
                        emit(cand, "screenshot_unknown", (p, ch),
                             "截图未显示选上/选下，可能位置并列")
            continue

        if choice_jp in POS_LABEL:
            # 上=第一个、中=中间、下=最后一个（顺序位置核对，不盲信模板 choice_index）
            def label_idx(p):
                n = len(p["dt0"])
                return {"(上)": 0, "(中)": n // 2, "(下)": n - 1}[choice_jp]
            fits = [(p, p["dt0"][label_idx(p)]) for p in multi
                    if choice_jp != "(中)" or len(p["dt0"]) >= 3]
            if len(fits) == 1:
                p, ch = fits[0]
                note = f"{choice_jp}=唯一真分支选项点第 {label_idx(p)+1}/{len(p['dt0'])} 个"
                if cand["choice_index"] is not None and cand["choice_index"] != label_idx(p):
                    note += f"；模板 choice_index={cand['choice_index']} 与实际顺序不符，按顺序对齐"
                emit(cand, "aligned_position", fits[0], note)
                aligned_candidates += 1
            elif len(fits) > 1:
                for pos in fits:
                    emit(cand, "ambiguous_multi_prompt", pos,
                         f"{choice_jp} 但事件有 {len(multi)} 个真分支选项点")
            else:
                emit(cand, "unaligned_no_multi_prompt",
                     detail=f"{choice_jp} 但事件真分支选项点={len(multi)}")
            continue

        if choice_jp == "(選択肢なし)":
            if not multi:
                emit(cand, "aligned_no_choice", detail="无选项事件")
                aligned_candidates += 1
            else:
                for p in multi:
                    emit(cand, "ambiguous_no_choice_label", (p, None),
                         f"标无选项但事件有 {len(multi)} 个多选点")
            continue

        # 真选项文字逐字对齐
        hits = [(p, ch) for p in ps for ch in p["choices"]
                if ch["choice_jp"].strip() == choice_jp]
        if len(hits) == 1:
            emit(cand, "aligned_text", hits[0], "选项文字逐字唯一命中")
            aligned_candidates += 1
        elif len(hits) > 1:
            for pos in hits:
                emit(cand, "ambiguous_text_multi", pos, f"同文选项 {len(hits)} 处")
        elif not multi:
            emit(cand, "aligned_no_choice_result",
                 detail="标签不在 story 选项中，事件无真多选点，按无选项结果分支对齐")
            aligned_candidates += 1
        else:
            emit(cand, "unaligned_text_not_found",
                 detail="选项文字在 story 选项中无逐字命中（可能是结果/分支标签）")

    db.executemany("INSERT OR REPLACE INTO reward_alignment VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                   out_rows)
    db.commit()
    total = len(cands)
    print(f"候选总数={total} 唯一对齐={aligned_candidates} "
          f"对齐率={aligned_candidates/total:.1%} 未唯一对齐={total-aligned_candidates}")
    for status, n in status_count.most_common():
        print(f"  {status}: 对齐行 {n}")
    db.close()


if __name__ == "__main__":
    main()
