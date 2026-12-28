#!/usr/bin/env python3
"""把 CDN story 自提取结果入事件引擎 SQLite。

输入：data/story-cdn-20261228/story-choices.jsonl
      （tools/extract_story_cdn.mjs 自己从官方 CDN storytimeline 提取，不抄仓库）
输出表：
  story_cdn_events(story_id, title_jp, text_lines, prompt_count, bundle_name, source)
  story_choices(story_id, prompt_index, speaker_jp, prompt_jp, choice_index,
                choice_jp, next_block, difference_type, difference_flag)
口径：标题/选项/分支是 CDN story 实物定版；选项奖励效果不在 story 里，
      仍是服务端下发，本表不含效果、不编数值。
"""
import json, sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data/event_engine.sqlite"
SRC = ROOT / "data/story-cdn-20261228/story-choices.jsonl"

def main():
    rows, errors = [], []
    for line in SRC.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        (errors if r.get("error") else rows).append(r)
    # 同 story_id 重复时保留最后一条（断点续跑不产生重复，防御性去重）
    rows = list({r["story_id"]: r for r in rows}.values())

    db = sqlite3.connect(DB)
    db.execute("DROP TABLE IF EXISTS story_cdn_events")
    db.execute("DROP TABLE IF EXISTS story_choices")
    db.execute("""CREATE TABLE story_cdn_events(
        story_id INT PRIMARY KEY, title_jp TEXT, text_lines INT, prompt_count INT,
        bundle_name TEXT, source TEXT)""")
    db.execute("""CREATE TABLE story_choices(
        story_id INT, prompt_index INT, speaker_jp TEXT, prompt_jp TEXT,
        choice_index INT, choice_jp TEXT, next_block INT,
        difference_type INT, difference_flag INT)""")
    db.execute("CREATE INDEX idx_story_choices_story ON story_choices(story_id)")
    db.execute("CREATE INDEX idx_story_choices_text ON story_choices(choice_jp)")

    n_choices = n_multi = 0
    for r in rows:
        prompts = r.get("prompts") or []
        db.execute("INSERT INTO story_cdn_events VALUES (?,?,?,?,?,?)",
                   (r["story_id"], r.get("title", ""), r.get("text_lines", 0),
                    len(prompts), r.get("bundle_name", ""), r.get("source", "")))
        for pi, p in enumerate(prompts):
            if len(p["choices"]) >= 2:
                n_multi += 1
            for ci, c in enumerate(p["choices"]):
                db.execute("INSERT INTO story_choices VALUES (?,?,?,?,?,?,?,?,?)",
                           (r["story_id"], pi, p.get("speaker", ""), p.get("prompt", ""),
                            ci, c["text"], c["next_block"],
                            c["difference_type"], c["difference_flag"]))
                n_choices += 1
    db.commit()

    total = db.execute("SELECT COUNT(*) FROM story_cdn_events").fetchone()[0]
    with_prompt = db.execute(
        "SELECT COUNT(*) FROM story_cdn_events WHERE prompt_count>0").fetchone()[0]
    mismatch = db.execute(
        "SELECT COUNT(*) FROM story_cdn_events s JOIN events e ON e.story_id=s.story_id "
        "WHERE s.title_jp<>'' AND e.title_jp<>s.title_jp").fetchone()[0]
    db.close()
    print(f"story_cdn_events={total} 有选项事件={with_prompt} 选项行={n_choices} "
          f"多选提示={n_multi} 提取失败={len(errors)} 标题与master不一致行={mismatch}")

if __name__ == "__main__":
    main()
