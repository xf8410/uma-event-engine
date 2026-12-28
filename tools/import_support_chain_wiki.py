#!/usr/bin/env python3
"""支援卡育成事件（随机/通常+连续）日服Wiki补全导入。

口径（用户2026-12-28）：
- 育成事件不在支援卡面板里的也要拿：events表全owner审计，support_chara随机事件、
  support_card连续事件、uma/system/scenario事件分开计覆盖，不只面板5个。
- 面板感叹号(i)里连续事件小技能显示不全：每选项hint_skills单独入
  event_hint_candidates表，small(白/小技能)与gold(金技能)分kind，可直接查。
- 只抄日服Wiki(Wikiru/GameWith/神ゲー等)，不抄国服；冲突并列多行不合并。
输入：data/wiki-jp-20261228/support-chain*.json（cards[].events[]每选项一行）
幂等：按card_id删旧候选/提示再插入；不碰共通/隐藏/截图候选。
同时生成 support-event-audit.json：全owner覆盖+每张支援卡缺口清单（批量补全用）。
"""
import glob, json, sqlite3
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data/event_engine.sqlite"
SRC = ROOT / "data/wiki-jp-20261228"

def main():
    db = sqlite3.connect(DB)
    db.execute("""CREATE TABLE IF NOT EXISTS event_hint_candidates(
        story_id INT, card_id INT, chara_id INT, title_jp TEXT, choice_index INT,
        branch TEXT, skill_jp TEXT, skill_zh TEXT, hint_lv INT, kind TEXT,
        source_name TEXT, source_url TEXT, server TEXT, confidence TEXT, fetched_at TEXT)""")
    db.execute("CREATE INDEX IF NOT EXISTS idx_ehc_story ON event_hint_candidates(story_id)")
    db.execute("CREATE INDEX IF NOT EXISTS idx_ehc_skill ON event_hint_candidates(skill_jp)")

    files = sorted(glob.glob(str(SRC / "support-chain*.json")))
    cards, rows, hints = [], 0, 0
    for fp in files:
        data = json.loads(Path(fp).read_text(encoding="utf-8"))
        for card in data.get("cards", []):
            cards.append(card)
            cid = card["card_id"]
            db.execute("DELETE FROM event_reward_candidates WHERE card_id=?", (cid,))
            db.execute("DELETE FROM event_hint_candidates WHERE card_id=?", (cid,))
            for e in card.get("events", []):
                assert e.get("hint_skills") is not None, f"缺hint_skills字段(小技能必须显式列,无则[]): {fp} {e.get('title_jp')}"
                db.execute("INSERT INTO event_reward_candidates VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (e.get("story_id"), card.get("chara_id"), e["title_jp"], e.get("choice_index"),
                     e.get("choice_jp"), e.get("branch"), e.get("rewards_jp"), e.get("rewards_zh"),
                     e.get("source_name"), e.get("source_url"), "JP",
                     e.get("confidence", "candidate"), "2026-12-28",
                     None, None, cid, 1))
                rows += 1
                for h in e["hint_skills"]:
                    assert h["kind"] in ("small", "gold"), h
                    db.execute("INSERT INTO event_hint_candidates VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (e.get("story_id"), cid, card.get("chara_id"), e["title_jp"],
                         e.get("choice_index"), e.get("branch"), h["name_jp"], h.get("name_zh"),
                         h.get("hint_lv"), h["kind"], e.get("source_name"),
                         e.get("source_url"), "JP", e.get("confidence", "candidate"), "2026-12-28"))
                    hints += 1
    # events状态：有候选标候选，有冲突标冲突（只升不降其余保持）
    db.execute("""UPDATE events SET reward_status='日服Wiki候选（未定版）'
        WHERE story_id IN (SELECT story_id FROM event_reward_candidates)""")
    db.execute("""UPDATE events SET reward_status='日服Wiki冲突并列（待采集定版）'
        WHERE story_id IN (SELECT story_id FROM event_reward_candidates WHERE confidence='conflict')""")
    db.commit()

    # 网站分片同步reward_candidates（全量重挂，与import_wiki_jp_rewards同口径）
    by_story = defaultdict(list)
    for r in db.execute("SELECT story_id,choice_index,choice_jp,branch,rewards_jp,rewards_zh,"
                        "source_name,confidence,scenario_jp,scenario_zh,card_id,choice_known "
                        "FROM event_reward_candidates WHERE story_id IS NOT NULL "
                        "ORDER BY choice_index,source_name"):
        by_story[r[0]].append({"choice": r[1], "choice_jp": r[2], "branch": r[3],
            "rewards_jp": r[4], "rewards_zh": r[5], "source": r[6], "confidence": r[7],
            "scenario_jp": r[8], "scenario_zh": r[9], "card_id": r[10], "choice_known": r[11]})
    for p in (ROOT / "docs/data").glob("*.json"):
        if p.name == "index.json": continue
        d = json.loads(p.read_text(encoding="utf-8"))
        changed = False
        for lst in d.get("events", {}).values():
            for e in lst:
                new = by_story.get(e.get("story_id"))
                if new and e.get("reward_candidates") != new:
                    e["reward_candidates"] = new; changed = True
        if changed:
            p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")

    # 审计：不在面板的事件也要拿——全owner唯一story覆盖
    cand = {r[0] for r in db.execute(
        "SELECT DISTINCT story_id FROM event_reward_candidates WHERE story_id IS NOT NULL")}
    audit = {"generated": "2026-12-28", "server": "JP only",
             "note": "面板=支援卡详情育成事件页(随机2+连续3);不在面板=uma_chara/uma_card/system/support_chara多余事件等,全owner审计",
             "owners": {}, "support_cards_total": 0, "support_cards_filled": [],
             "support_cards_missing": []}
    for owner, in db.execute("SELECT DISTINCT owner_type FROM events"):
        uniq = {}
        for sid, title in db.execute("SELECT story_id,title_jp FROM events WHERE owner_type=?", (owner,)):
            uniq.setdefault(sid, title)
        audit["owners"][owner] = {"unique_story": len(uniq),
            "title_none": sum(1 for t in uniq.values() if not t),
            "with_reward_candidate": sum(1 for s in uniq if s in cand),
            "missing": sum(1 for s in uniq if s not in cand)}
    filled = {c["card_id"] for c in cards}
    for cid, name, rar, chara in db.execute(
            "SELECT support_card_id,name_jp,rarity,chara_id FROM support_cards ORDER BY support_card_id"):
        audit["support_cards_total"] += 1
        (audit["support_cards_filled"] if cid in filled else audit["support_cards_missing"]).append(
            {"card_id": cid, "name_jp": name, "rarity": rar, "chara_id": chara})
    (SRC / "support-event-audit.json").write_text(
        json.dumps(audit, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"files={[Path(f).name for f in files]} cards={len(cards)} choice_rows={rows} hint_rows={hints}")
    print("owners:", json.dumps(audit["owners"], ensure_ascii=False))
    print(f"support_cards filled={len(audit['support_cards_filled'])}/{audit['support_cards_total']} "
          f"missing={len(audit['support_cards_missing'])}")
    print("hint kind:", db.execute("SELECT kind,COUNT(*) FROM event_hint_candidates GROUP BY 1").fetchall())
    print("candidates total:", db.execute("SELECT COUNT(*) FROM event_reward_candidates").fetchone()[0])

if __name__ == "__main__":
    main()
