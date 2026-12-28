#!/usr/bin/env python3
"""把 CDN story 全部对话逐句提取结果入事件引擎 SQLite（只新增表，不动旧表）。

输入：data/story-cdn-20261228/story-lines.jsonl
      （tools/extract_story_cdn.mjs 从官方 CDN storytimeline 提取）
输出新表：
  story_lines(story_id, block_index, clip_index, line_index, prompt_index,
              speaker_jp, text_jp, chara_id, text_type, next_block,
              difference_type, difference_flag, is_choice_prompt)
  story_line_choices(story_id, block_index, clip_index, prompt_index,
                     choice_index, choice_jp, next_block, loop_exit_next_block,
                     difference_type, difference_flag)
顺序口径：block_index = 主对象 BlockList 的 BlockIndex（剧情块顺序），
clip_index = 块内 TextTrack.ClipList 先后，line_index = 全事件逐句顺序，
prompt_index = 选项点（check event）按剧情顺序编号（非选项点为 -1），
choice_index = 选项点内选项先后（上/中/下）。
旧表 story_cdn_events / story_choices 不删除、不覆盖。
"""
import json, sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data/event_engine.sqlite"
SRC = ROOT / "data/story-cdn-20261228/story-lines.jsonl"


def main():
    rows, errors = [], []
    for line in SRC.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        (errors if r.get("error") else rows).append(r)
    rows = list({r["story_id"]: r for r in rows}.values())

    db = sqlite3.connect(DB)
    db.execute("""CREATE TABLE IF NOT EXISTS story_lines(
        story_id INT, block_index INT, clip_index INT, line_index INT,
        prompt_index INT, speaker_jp TEXT, text_jp TEXT, chara_id INT,
        text_type INT, next_block INT, difference_type INT,
        difference_flag INT, is_choice_prompt INT,
        PRIMARY KEY(story_id, block_index, clip_index))""")
    db.execute("""CREATE TABLE IF NOT EXISTS story_line_choices(
        story_id INT, block_index INT, clip_index INT, prompt_index INT,
        choice_index INT, choice_jp TEXT, next_block INT,
        loop_exit_next_block INT, difference_type INT, difference_flag INT,
        PRIMARY KEY(story_id, block_index, clip_index, choice_index))""")
    db.execute("CREATE INDEX IF NOT EXISTS idx_story_lines_story ON story_lines(story_id, line_index)")
    db.execute("CREATE INDEX IF NOT EXISTS idx_story_line_choices_text ON story_line_choices(choice_jp)")

    n_lines = n_choices = n_prompts = n_orphan = n_missing = 0
    for r in rows:
        for li, ln in enumerate(r.get("lines") or []):
            if "missing_path_id" in ln:
                n_missing += 1
                continue
            choices = ln.get("choices") or []
            if ln["block_index"] == -1:
                n_orphan += 1
            if choices:
                n_prompts += 1
            db.execute("INSERT OR REPLACE INTO story_lines VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                       (r["story_id"], ln["block_index"], ln["clip_index"], li,
                        ln.get("prompt_index", -1), ln.get("speaker", ""),
                        ln.get("text", ""), ln.get("chara_id", -1),
                        ln.get("text_type", 0), ln.get("next_block"),
                        ln.get("difference_type"), ln.get("difference_flag"),
                        1 if choices else 0))
            n_lines += 1
            for ci, c in enumerate(choices):
                db.execute("INSERT OR REPLACE INTO story_line_choices VALUES (?,?,?,?,?,?,?,?,?,?)",
                           (r["story_id"], ln["block_index"], ln["clip_index"],
                            ln.get("prompt_index", -1), ci, c["text"],
                            c["next_block"], c.get("loop_exit_next_block", -1),
                            c["difference_type"], c["difference_flag"]))
                n_choices += 1
    db.commit()

    total_stories = db.execute("SELECT COUNT(DISTINCT story_id) FROM story_lines").fetchone()[0]
    old_lines = db.execute("SELECT COALESCE(SUM(text_lines),0) FROM story_cdn_events").fetchone()[0]
    old_choices = db.execute("SELECT COUNT(*) FROM story_choices").fetchone()[0]
    db.close()
    print(f"story_lines 事件={total_stories} 逐句行={n_lines} 选项点={n_prompts} "
          f"选项行={n_choices} 孤儿行={n_orphan} 缺失引用={n_missing} 提取失败={len(errors)}")
    print(f"对照旧表: story_cdn_events text_lines合计={old_lines} story_choices行={old_choices}")


if __name__ == "__main__":
    main()
