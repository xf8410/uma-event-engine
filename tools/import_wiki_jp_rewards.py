#!/usr/bin/env python3
"""把日服 Wiki 事件奖励候选抄入事件引擎（只日服，不抄国服）。

输入：data/wiki-jp-20261228/*.json（common-events / conflicts-oguri / hidden-kamigame）
口径：全部标 candidate/conflict，不冒充定版；冲突并列多行，不合并、不平均。
共通事件按 title_jp 精确匹配 events.story_id 展开；隐藏事件按角色日文名+事件名入 hidden 候选表。
"""
import json, sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data/event_engine.sqlite"
SRC = ROOT / "data/wiki-jp-20261228"

def load(name):
    p = SRC / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []

def main():
    db = sqlite3.connect(DB)
    db.execute("DROP TABLE IF EXISTS event_reward_candidates")
    db.execute("""CREATE TABLE event_reward_candidates(
        story_id INT, chara_id INT, title_jp TEXT, choice_index INT, choice_jp TEXT,
        branch TEXT, rewards_jp TEXT, rewards_zh TEXT, source_name TEXT, source_url TEXT,
        server TEXT, confidence TEXT, fetched_at TEXT,
        scenario_jp TEXT, scenario_zh TEXT, card_id INT, choice_known INT)""")
    db.execute("CREATE INDEX idx_erc_story ON event_reward_candidates(story_id)")
    db.execute("CREATE INDEX idx_erc_title ON event_reward_candidates(title_jp)")

    rows = 0; matched_titles = set(); unmatched = []
    for name in ("common-events.json", "conflicts-oguri.json", "screenshot-observations.json"):
        for r in load(name):
            assert r.get("server", "JP") == "JP", f"非日服来源拒绝入仓: {r}"
            if r.get("story_id"):
                targets = [(r["story_id"], r.get("chara_id"))]
            else:
                # 日服 Wiki 通称 -> master 事件名别名（实物核对）
                alias = {"夏合宿": "夏合宿（2年目）にて"}
                title = alias.get(r["title_jp"], r["title_jp"])
                if r["title_jp"] == "目標外レースによる連続出走ペナルティ":
                    title = {"レース疲れ": "レース疲れ",
                             "連続出走で…": "連続出走で……"}.get(r.get("choice_jp"), title)
                targets = db.execute(
                    "SELECT story_id,chara_id FROM events WHERE title_jp=?",
                    (title,)).fetchall()
            if not targets:
                # 通用模板无对应 story_id（如大食い共通）：留空 story_id 保存，不丢弃不硬挂
                unmatched.append((name, r["title_jp"]))
                targets = [(None, None)]
            matched_titles.add(r["title_jp"])
            for story_id, chara_id in targets:
                db.execute("INSERT INTO event_reward_candidates VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (story_id, chara_id, r["title_jp"], r.get("choice_index"),
                     r.get("choice_jp"), r.get("branch"), r.get("rewards_jp"),
                     r.get("rewards_zh"), r.get("source_name"), r.get("source_url"),
                     "JP", r.get("confidence", "candidate"), r.get("fetched_at", "2026-12-28"),
                     r.get("scenario_jp"), r.get("scenario_zh"), r.get("card_id"),
                     r.get("choice_known", 1 if r.get("choice_index") is not None else 0)))
                rows += 1

    # 隐藏事件：神ゲー总表候选，角色名对 characters.name_jp
    db.execute("DROP TABLE IF EXISTS hidden_event_candidates")
    db.execute("""CREATE TABLE hidden_event_candidates(
        chara_id INT, chara_jp TEXT, title_jp TEXT, condition_jp TEXT, branch TEXT,
        rewards_jp TEXT, source_name TEXT, source_url TEXT, server TEXT,
        confidence TEXT, fetched_at TEXT)""")
    hidden = load("hidden-kamigame.json"); hrows = 0; hunmatched = set()
    for r in hidden:
        assert r.get("server", "JP") == "JP"
        c = db.execute("SELECT chara_id FROM characters WHERE name_jp=?",
                       (r.get("chara_jp"),)).fetchone()
        if not c: hunmatched.add(r.get("chara_jp"))
        db.execute("INSERT INTO hidden_event_candidates VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (c[0] if c else None, r.get("chara_jp"), r.get("title_jp"),
             r.get("condition_jp"), r.get("branch"), r.get("rewards_jp"),
             r.get("source_name"), r.get("source_url"), "JP",
             r.get("confidence", "candidate"), r.get("fetched_at", "2026-12-28")))
        hrows += 1

    # events.reward_status：有候选的标候选，冲突的标冲突，其余保持待采集
    db.execute("""UPDATE events SET reward_status='日服Wiki候选（未定版）'
        WHERE story_id IN (SELECT story_id FROM event_reward_candidates)""")
    db.execute("""UPDATE events SET reward_status='日服Wiki冲突并列（待采集定版）'
        WHERE story_id IN (SELECT story_id FROM event_reward_candidates
                           WHERE confidence='conflict')""")
    db.commit()

    # 同步网站分片：事件条目挂 reward_candidates，隐藏事件换神ゲー候选全量
    docs = ROOT / "docs/data"
    by_story = {}
    for r in db.execute("SELECT story_id,choice_index,choice_jp,branch,rewards_jp,"
                        "rewards_zh,source_name,confidence,scenario_jp,scenario_zh,card_id,choice_known "
                        "FROM event_reward_candidates "
                        "WHERE story_id IS NOT NULL ORDER BY choice_index,source_name"):
        by_story.setdefault(r[0], []).append(
            {"choice": r[1], "choice_jp": r[2], "branch": r[3], "rewards_jp": r[4],
             "rewards_zh": r[5], "source": r[6], "confidence": r[7],
             "scenario_jp": r[8], "scenario_zh": r[9], "card_id": r[10],
             "choice_known": r[11]})
    hidden_by_chara = {}
    for r in db.execute("SELECT chara_id,title_jp,condition_jp,branch,rewards_jp "
                        "FROM hidden_event_candidates WHERE chara_id IS NOT NULL"):
        hidden_by_chara.setdefault(r[0], []).append(
            {"event": r[1], "cond": r[2], "branch": r[3], "rewards": r[4],
             "source": "神ゲー攻略（日服Wiki候选）"})
    for p in docs.glob("*.json"):
        if p.name == "index.json": continue
        d = json.loads(p.read_text(encoding="utf-8"))
        for lst in d.get("events", {}).values():
            for e in lst:
                if e.get("story_id") in by_story:
                    e["reward_candidates"] = by_story[e["story_id"]]
                else:
                    e.pop("reward_candidates", None)
        if d.get("chara_id") in hidden_by_chara:
            d["hidden"] = hidden_by_chara[d["chara_id"]]
        p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    idxp = docs / "index.json"
    idx = json.loads(idxp.read_text(encoding="utf-8"))
    for x in idx:
        x["hidden"] = len(hidden_by_chara.get(x["id"], []))
    idxp.write_text(json.dumps(idx, ensure_ascii=False), encoding="utf-8")

    print(f"event_reward_candidates={rows} matched_titles={len(matched_titles)} "
          f"unmatched={unmatched}")
    print(f"hidden_event_candidates={hrows} unmatched_chara={sorted(x for x in hunmatched if x)}")
    print("events status:", db.execute(
        "SELECT reward_status,COUNT(*) FROM events GROUP BY 1").fetchall())

if __name__ == "__main__":
    main()
