#!/usr/bin/env python3
"""事件引擎快查（热加载）：SQLite 索引查询，数据库文件更新后自动重开连接。

用法：
  python3 engine/query.py 东海帝王
  python3 engine/query.py 1003
  python3 engine/query.py --skill ライトニングステップ
  python3 engine/query.py --event 大食い
  python3 engine/query.py --watch 东海帝王   # 常驻，库文件一变就重查（热加载）
"""
import sqlite3, sys, time
from pathlib import Path

DB = Path(__file__).resolve().parent.parent / "data/event_engine.sqlite"

class Engine:
    """热加载：每次查询前看 mtime，变了就重连，不用重启。"""
    def __init__(self):
        self.mtime = None; self.conn = None
    def db(self):
        m = DB.stat().st_mtime
        if m != self.mtime:
            if self.conn: self.conn.close()
            self.conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
            self.conn.row_factory = sqlite3.Row
            self.mtime = m
        return self.conn
    def character(self, q):
        db = self.db()
        rows = db.execute(
            "SELECT * FROM characters WHERE chara_id=? OR name_zh LIKE ? OR name_jp LIKE ?",
            (q if q.isdigit() else -1, f"%{q}%", f"%{q}%")).fetchall()
        out = []
        for c in rows:
            cid = c["chara_id"]
            out.append(dict(c))
            out[-1]["uma_cards"] = [dict(r) for r in db.execute(
                "SELECT * FROM uma_cards WHERE chara_id=?", (cid,))]
            for card in out[-1]["uma_cards"]:
                card["skills"] = [dict(r) for r in db.execute(
                    "SELECT kind,skill_name_jp,cost FROM uma_skills WHERE card_id=?", (card["card_id"],))]
            out[-1]["support_cards"] = [dict(r) for r in db.execute(
                "SELECT * FROM support_cards WHERE chara_id=? ORDER BY rarity DESC", (cid,))]
            for s in out[-1]["support_cards"]:
                s["hints"] = [dict(r) for r in db.execute(
                    "SELECT slot,gain,value FROM support_hints WHERE support_card_id=?",
                    (s["support_card_id"],))]
            out[-1]["event_count"] = db.execute(
                "SELECT COUNT(*) FROM events WHERE chara_id=?", (cid,)).fetchone()[0]
        return out
    def skill(self, q):
        db = self.db()
        return {
            "uma": [dict(r) for r in db.execute(
                "SELECT u.card_name_jp,s.kind,s.skill_name_jp,s.cost FROM uma_skills s "
                "JOIN uma_cards u ON u.card_id=s.card_id WHERE s.skill_name_jp LIKE ?", (f"%{q}%",))],
            "support_hint": [dict(r) for r in db.execute(
                "SELECT c.name_jp,c.rarity,h.slot,h.gain,h.value FROM support_hints h "
                "JOIN support_cards c ON c.support_card_id=h.support_card_id WHERE h.gain LIKE ?",
                (f"%{q}%",))],
        }
    def rival(self, q):
        db = self.db()
        return [dict(r) for r in db.execute(
            "SELECT chara_jp,turn,race_jp,rival_jp,speed,stamina,pow,guts,wiz,"
            "npc_skills,condition_type FROM rival_full "
            "WHERE chara_id=? OR chara_jp LIKE ? OR rival_jp LIKE ? OR race_jp LIKE ? "
            "ORDER BY chara_id,turn LIMIT 500",
            (q if q.isdigit() else -1, f"%{q}%", f"%{q}%", f"%{q}%"))]
    def hidden(self, q=""):
        db = self.db()
        return [dict(r) for r in db.execute(
            "SELECT c.name_zh,c.name_jp,h.event_jp,h.condition_zh,h.rewards_zh,h.confidence "
            "FROM hidden_events h JOIN characters c ON c.chara_id=h.chara_id "
            "WHERE c.name_zh LIKE ? OR c.name_jp LIKE ? OR h.event_jp LIKE ?",
            (f"%{q}%", f"%{q}%", f"%{q}%"))]
    def event(self, q):
        db = self.db()
        out = [dict(r) for r in db.execute(
            "SELECT story_id,chara_id,owner_type,title_jp,reward_status FROM events "
            "WHERE title_jp LIKE ? LIMIT 200", (f"%{q}%",))]
        # CDN story 自提取选项（标题/选项/分支定版，效果不在 story 里）；旧库无此表时跳过
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                      "AND name='story_choices'").fetchone():
            for e in out:
                e["story_choices"] = [dict(r) for r in db.execute(
                    "SELECT prompt_index,speaker_jp,prompt_jp,choice_index,choice_jp,"
                    "next_block,difference_type,difference_flag FROM story_choices "
                    "WHERE story_id=? ORDER BY prompt_index,choice_index",
                    (e["story_id"],))]
        # 日服 Wiki 奖励候选（冲突并列不合并）；旧库无此表时跳过
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                      "AND name='event_reward_candidates'").fetchone():
            for e in out:
                e["reward_candidates"] = [dict(r) for r in db.execute(
                    "SELECT choice_index,choice_jp,branch,rewards_jp,rewards_zh,"
                    "source_name,confidence,scenario_jp,scenario_zh,card_id,choice_known "
                    "FROM event_reward_candidates "
                    "WHERE story_id=? ORDER BY choice_index,source_name",
                    (e["story_id"],))]
        # 连续事件小技能/金技能提示（面板感叹号显示不全，日服Wiki补全）
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                      "AND name='event_hint_candidates'").fetchone():
            for e in out:
                e["hint_candidates"] = [dict(r) for r in db.execute(
                    "SELECT card_id,choice_index,branch,skill_jp,skill_zh,hint_lv,kind,"
                    "source_name,confidence FROM event_hint_candidates "
                    "WHERE story_id=? ORDER BY choice_index,kind,skill_jp",
                    (e["story_id"],))]
        return out

def show_character(eng, q):
    for c in eng.character(q):
        print(f"# {c['name_zh'] or c['name_jp']}（{c['name_jp']}）id={c['chara_id']} 事件{c['event_count']}条")
        for card in c["uma_cards"]:
            print(f"马娘 {card['card_name_jp']}: " +
                  "、".join(f"{s['skill_name_jp']}({s['kind']})" for s in card["skills"]))
        for s in c["support_cards"]:
            print(f"支援[{s['rarity']}] {s['name_jp']}: " +
                  "、".join(f"{h['gain']}{h['value']}" for h in s["hints"]))

if __name__ == "__main__":
    args = sys.argv[1:]
    watch = "--watch" in args
    args = [a for a in args if a != "--watch"]
    eng = Engine()
    def run():
        if args and args[0] == "--skill":
            r = eng.skill(args[1])
            for x in r["uma"]: print("马娘", x)
            for x in r["support_hint"]: print("支援启发", x)
        elif args and args[0] == "--rival":
            for x in eng.rival(args[1]): print(x)
        elif args and args[0] == "--hidden":
            for x in eng.hidden(args[1] if len(args)>1 else ""): print(x)
        elif args and args[0] == "--event":
            for x in eng.event(args[1]): print(x)
        else:
            show_character(eng, args[0] if args else "东海帝王")
    run()
    if watch:
        print("热加载监听中，库文件更新自动重查，Ctrl+C 退出")
        last = DB.stat().st_mtime
        while True:
            time.sleep(1)
            m = DB.stat().st_mtime
            if m != last:
                last = m; print("--- 数据已更新，热加载重查 ---"); run()
