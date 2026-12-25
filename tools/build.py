#!/usr/bin/env python3
"""事件引擎构建：把 uma-event-db 的 master 提取物按角色合并。

输入（本地，不入仓）：~/workspace/projects/uma-event-db/*.json
输出：
  data/event_engine.sqlite   主库（不用大 JSON，几万条走 SQLite 索引快查）
  characters/<chara_id>/README.md  一个角色一个目录：马娘原皮/换皮 + SSR/SR/R 支援卡同目录
  docs/data/index.json       网站索引（只含角色名单，首屏热加载这一份）
  docs/data/<chara_id>.json  单角色分片（点谁加载谁，不全量下载）
证据口径：master 定版 / 社区候选 / 服务端未知，三档分开写，不编数值。
"""
import json, sqlite3, collections, html
from pathlib import Path

SRC = Path.home() / "workspace/projects/uma-event-db"
ROOT = Path(__file__).resolve().parent.parent
NAMES_ZH = {}
p = Path.home() / "workspace/projects/chibi-studio-zh/names-zh.json"
if p.exists():
    NAMES_ZH = {int(k): v for k, v in json.loads(p.read_text()).items()}

cards = json.loads((SRC / "card-initial-skills.json").read_text())["cards"]
supports = json.loads((SRC / "support-hint-skills.json").read_text())["support_cards"]
events = json.loads((SRC / "events-skeleton.json").read_text())
targets = json.loads((SRC / "target-races.json").read_text())
rivals = json.loads((SRC / "rivals.json").read_text())
hidden = json.loads((SRC / "hidden-events.json").read_text())["events"]

# ---- 按角色归组：同名马娘与支援卡放一起 ----
chars = {}
def char(cid, name_jp=""):
    c = chars.setdefault(cid, dict(chara_id=cid, name_jp=name_jp, name_zh=NAMES_ZH.get(cid, ""),
        uma_cards=[], support_cards=[], events_shared=[], events_card=[], events_support=[],
        targets=[], rivals=[], hidden=[]))
    if name_jp and not c["name_jp"]: c["name_jp"] = name_jp
    return c

for card in cards: char(card["chara_id"], card["chara_name_ja"])["uma_cards"].append(card)
for s in supports: char(s["chara_id"], s["chara_name_jp"])["support_cards"].append(s)
card_owner = {c["card_id"]: c["chara_id"] for c in cards}
sup_owner = {s["support_card_id"]: s["chara_id"] for s in supports}
system_events = []
for e in events:
    t = e["owner_type"]
    if t == "uma_chara" and e["card_chara_id"]: char(e["card_chara_id"])["events_shared"].append(e)
    elif t == "uma_card" and e["card_id"] in card_owner: char(card_owner[e["card_id"]])["events_card"].append(e)
    elif t == "support_card" and e["support_card_id"] in sup_owner: char(sup_owner[e["support_card_id"]])["events_support"].append(e)
    elif t == "support_chara" and e["support_chara_id"]: char(e["support_chara_id"])["events_support"].append(e)
    else: system_events.append(e)
for r in targets["routes"]:
    if r.get("chara_id"): char(r["chara_id"], r.get("chara_name_ja", ""))["targets"].append(r)
for r in rivals: char(r["chara_id"], r.get("chara", ""))["rivals"].append(r)
for h in hidden:
    if h.get("chara_id_master"): char(h["chara_id_master"], h.get("chara", ""))["hidden"].append(h)

RARITY = {1: "R", 2: "SR", 3: "SSR"}

def uma_skill_rows(card):
    rows = []
    uniq = card.get("unique_skill_by_card_rarity") or []
    if uniq:
        u = uniq[0]
        rows.append(("固有（随星级Lv1-3）", u.get("skill_name_ja") or u.get("skill_name_jp") or str(u), ""))
    for s in card.get("skills") or []:
        rows.append((s["need_rank_meaning_zh"], s["skill_name_ja"], f"{s['need_skill_point']}Pt"))
    return rows

def support_hint_rows(s):
    rows = []
    for g in s.get("hint_groups") or []:
        for h in g.get("skill_hints") or []:
            rows.append((f"启发槽{g['hint_group']}", h["skill_name_jp"], f"提示Lv+{h['hint_level_gain']}"))
        for st in g.get("stat_gains") or []:
            rows.append((f"启发槽{g['hint_group']}", st.get("target_name_zh") or str(st.get("target")), f"+{st.get('value')}"))
    return rows

# ---- SQLite 主库 ----
db_path = ROOT / "data/event_engine.sqlite"
db_path.parent.mkdir(exist_ok=True)
if db_path.exists(): db_path.unlink()
db = sqlite3.connect(db_path)
db.executescript("""
CREATE TABLE characters(chara_id INTEGER PRIMARY KEY, name_jp TEXT, name_zh TEXT,
  uma_card_count INT, support_card_count INT, event_count INT);
CREATE TABLE uma_cards(card_id INT PRIMARY KEY, chara_id INT, card_name_jp TEXT, rarity INT);
CREATE TABLE uma_skills(card_id INT, kind TEXT, skill_name_jp TEXT, cost TEXT);
CREATE TABLE support_cards(support_card_id INT PRIMARY KEY, chara_id INT, name_jp TEXT,
  rarity TEXT, command_zh TEXT);
CREATE TABLE support_hints(support_card_id INT, slot TEXT, gain TEXT, value TEXT);
CREATE TABLE events(story_id INT, chara_id INT, owner_type TEXT, title_jp TEXT,
  reward_status TEXT);
CREATE TABLE target_races(chara_id INT, turn INT, race_name_jp TEXT, condition_zh TEXT,
  fan_1st INT, reward_note TEXT);
CREATE TABLE rivals(chara_id INT, turn INT, rival_jp TEXT, npc_skills TEXT, reward_note TEXT);
CREATE TABLE hidden_events(chara_id INT, event_jp TEXT, condition_zh TEXT, rewards_zh TEXT,
  confidence TEXT);
CREATE INDEX idx_events_chara ON events(chara_id);
CREATE INDEX idx_events_title ON events(title_jp);
CREATE INDEX idx_uma_skills_name ON uma_skills(skill_name_jp);
CREATE INDEX idx_sup_hints_gain ON support_hints(gain);
""")
for cid, c in sorted(chars.items()):
    ev_count = len(c["events_shared"]) + len(c["events_card"]) + len(c["events_support"])
    db.execute("INSERT INTO characters VALUES(?,?,?,?,?,?)",
               (cid, c["name_jp"], c["name_zh"], len(c["uma_cards"]), len(c["support_cards"]), ev_count))
    for card in c["uma_cards"]:
        db.execute("INSERT INTO uma_cards VALUES(?,?,?,?)",
                   (card["card_id"], cid, card["card_name_ja"], card["default_rarity"]))
        for kind, name, cost in uma_skill_rows(card):
            db.execute("INSERT INTO uma_skills VALUES(?,?,?,?)", (card["card_id"], kind, name, cost))
    for s in c["support_cards"]:
        db.execute("INSERT INTO support_cards VALUES(?,?,?,?,?)",
                   (s["support_card_id"], cid, s["support_card_name_jp"], RARITY.get(s["rarity"], s["rarity"]), s.get("command_name_zh", "")))
        for slot, gain, val in support_hint_rows(s):
            db.execute("INSERT INTO support_hints VALUES(?,?,?,?)", (s["support_card_id"], slot, gain, val))
    for key in ("events_shared", "events_card", "events_support"):
        for e in c[key]:
            db.execute("INSERT INTO events VALUES(?,?,?,?,?)",
                       (e["story_id"], cid, e["owner_type"], e["title_jp"], "服务端下发，待采集"))
    for r in c["targets"]:
        for t in r.get("targets") or []:
            prog = t.get("program") or {}
            db.execute("INSERT INTO target_races VALUES(?,?,?,?,?,?)",
                       (cid, t.get("turn"), prog.get("race_name_ja", ""), t.get("condition_interpretation_zh", ""),
                        prog.get("fan_count_1st"), "目标不直接给技能提示；育成内属性/Pt服务端未知"))
    for r in c["rivals"]:
        db.execute("INSERT INTO rivals VALUES(?,?,?,?,?)",
                   (cid, r.get("turn"), r.get("rival", ""),
                    "、".join(x.get("skill_name_jp", "") if isinstance(x, dict) else str(x) for x in (r.get("npc_skills") or [])),
                    "宿敌表无奖励列；额外Pt/技能折扣服务端未知"))
    for h in c["hidden"]:
        db.execute("INSERT INTO hidden_events VALUES(?,?,?,?,?)",
                   (cid, h.get("event", ""), h.get("condition", ""), h.get("rewards", ""), "社区候选"))
for e in system_events:
    db.execute("INSERT INTO events VALUES(?,?,?,?,?)",
               (e["story_id"], None, e["owner_type"], e["title_jp"], "服务端下发，待采集"))
db.commit(); db.close()

# ---- 每角色目录 README + 网站分片 ----
index = []
for cid, c in sorted(chars.items()):
    title = f"{c['name_zh'] or c['name_jp']}（{c['name_jp']}）" if c["name_zh"] else c["name_jp"]
    lines = [f"# {title} · chara_id={cid}", "",
             "同名马娘（原皮/换皮）与支援卡（SSR/SR/R）放同一目录。证据口径：master 定版 / 社区候选 / 服务端未知。", ""]
    lines.append(f"## 马娘卡（{len(c['uma_cards'])} 张）")
    for card in c["uma_cards"]:
        lines.append(f"\n### {card['card_name_ja']}（card_id={card['card_id']}，★{card['default_rarity']}）")
        for kind, name, cost in uma_skill_rows(card):
            lines.append(f"- {kind}：{name} {cost}".rstrip())
    lines.append(f"\n## 支援卡（{len(c['support_cards'])} 张，卡面启发池）")
    lines.append("说明：下面是支援卡额外启发（hint）给的技能/属性，master 定版；卡面固有效果与事件金技能在事件奖励里，服务端下发待采集。")
    for s in sorted(c["support_cards"], key=lambda x: -x["rarity"]):
        lines.append(f"\n### [{RARITY.get(s['rarity'], s['rarity'])}] {s['support_card_name_jp']}（{s.get('command_name_zh','')}，id={s['support_card_id']}）")
        for slot, gain, val in support_hint_rows(s):
            lines.append(f"- {slot}：{gain} {val}")
        if not support_hint_rows(s): lines.append("- 无启发池（友人/团队卡）")
    lines.append(f"\n## 事件（共享 {len(c['events_shared'])} / 衣装独占 {len(c['events_card'])} / 支援 {len(c['events_support'])}）")
    lines.append("事件名与归属 master 定版；选项奖励（属性/体力/Pt/技能提示）服务端下发，待真机采集，未填不编。")
    for label, key in (("角色共享（换皮不变）", "events_shared"), ("衣装独占", "events_card"), ("支援卡/支援角色", "events_support")):
        if c[key]:
            lines.append(f"\n### {label}")
            for e in c[key]: lines.append(f"- {e['title_jp']}（story_id={e['story_id']}）")
    if c["targets"]:
        lines.append("\n## 目标比赛")
        lines.append("master 定版：目标达成不直接给技能提示，只给粉丝与账号道具；育成内属性/技能Pt增益服务端未知。")
        for r in c["targets"]:
            for t in r.get("targets") or []:
                prog = t.get("program") or {}
                lines.append(f"- turn{t.get('turn')} {prog.get('race_name_ja','')}：{t.get('condition_interpretation_zh','')}，夺冠粉丝{prog.get('fan_count_1st')}")
    if c["hidden"]:
        lines.append("\n## 隐藏事件（社区候选，未定版）")
        for h in c["hidden"]:
            lines.append(f"- {h.get('event','')}：{h.get('condition','')} → {h.get('rewards','')}")
    if c["rivals"]:
        lines.append(f"\n## 强敌/宿敌（{len(c['rivals'])} 条）")
        lines.append("master 宿敌表无奖励列；打赢额外 Pt/技能折扣服务端未知，社区例子见总报告，不逐条编。")
        seen = collections.Counter(r.get("rival", "") for r in c["rivals"])
        for name, n in seen.most_common(): lines.append(f"- {name} ×{n}")
    d = ROOT / "characters" / str(cid); d.mkdir(parents=True, exist_ok=True)
    (d / "README.md").write_text("\n".join(lines) + "\n")

    shard = dict(chara_id=cid, name_jp=c["name_jp"], name_zh=c["name_zh"],
        uma_cards=[dict(name=card["card_name_ja"], card_id=card["card_id"], rarity=card["default_rarity"],
                        skills=[list(r) for r in uma_skill_rows(card)]) for card in c["uma_cards"]],
        support_cards=[dict(name=s["support_card_name_jp"], id=s["support_card_id"],
                            rarity=RARITY.get(s["rarity"], str(s["rarity"])), command=s.get("command_name_zh", ""),
                            hints=[list(r) for r in support_hint_rows(s)])
                       for s in sorted(c["support_cards"], key=lambda x: -x["rarity"])],
        events={k: [dict(title=e["title_jp"], story_id=e["story_id"]) for e in c[k]]
                for k in ("events_shared", "events_card", "events_support")},
        targets=[dict(turn=t.get("turn"), race=(t.get("program") or {}).get("race_name_ja", ""),
                      cond=t.get("condition_interpretation_zh", ""), fan=(t.get("program") or {}).get("fan_count_1st"))
                 for r in c["targets"] for t in (r.get("targets") or [])],
        hidden=[dict(event=h.get("event", ""), cond=h.get("condition", ""), rewards=h.get("rewards", ""))
                for h in c["hidden"]],
        rivals=[dict(name=n, count=v) for n, v in collections.Counter(r.get("rival", "") for r in c["rivals"]).most_common()])
    (ROOT / "docs/data" / f"{cid}.json").write_text(json.dumps(shard, ensure_ascii=False))
    index.append(dict(id=cid, jp=c["name_jp"], zh=c["name_zh"], uma=len(c["uma_cards"]),
                      sup=len(c["support_cards"]),
                      ev=len(c["events_shared"]) + len(c["events_card"]) + len(c["events_support"]), hidden=len(c["hidden"])))
(ROOT / "docs/data/index.json").write_text(json.dumps(index, ensure_ascii=False))
print(f"characters={len(chars)} system_events={len(system_events)} db={db_path.stat().st_size}")
