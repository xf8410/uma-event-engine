#!/usr/bin/env python3
"""强敌技能全量入事件库（master 实物，幂等重跑）。

链：single_mode_rival -> single_mode_npc.skill_set_id -> skill_set(20槽)
    -> text_data category47 技能名 / category48 说明 / skill_data.rarity。
旧 rivals.npc_skills 是空分隔符 bug（查名类目错），本工具一并按
(chara_id,turn,rival_jp) 多重集顺序回填；权威明细在新表
rival_full（7370行）+ rival_skills（每强敌每技能一行）。
condition_type=2 通用宿敌无 NPC 面板、无技能，不编。
"""
import sqlite3, json, collections
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MASTER = Path.home() / "workspace/projects/uma-track-model/data/master-cdn.mdb"
DB = ROOT / "data/event_engine.sqlite"

m = sqlite3.connect(f"file:{MASTER}?mode=ro", uri=True); m.row_factory = sqlite3.Row
text = {(r[0], r[1]): r[2] for r in m.execute(
    "SELECT category,\"index\",text FROM text_data WHERE category IN (6,28,47,48,59)")}
rarity = {r[0]: r[1] for r in m.execute("SELECT id,rarity FROM skill_data")}
prog = {r["id"]: r for r in m.execute("SELECT * FROM single_mode_program")}
npc = {r["id"]: r for r in m.execute("SELECT * FROM single_mode_npc")}
skillsets = {}
for r in m.execute("SELECT * FROM skill_set"):
    skills = []
    for i in range(1, 21):
        sid, lv = r[f"skill_id{i}"], r[f"skill_level{i}"]
        if sid:
            skills.append((sid, lv, text.get((47, sid), ""), rarity.get(sid),
                           (text.get((48, sid), "") or "").replace("\\n", "")))
    skillsets[r["id"]] = skills

rows = list(m.execute("SELECT * FROM single_mode_rival ORDER BY id"))
full, skill_rows = [], []
for r in rows:
    p = prog.get(r["race_program_id"])
    n = npc.get(r["single_mode_npc_id"]) if r["single_mode_npc_id"] else None
    skills = skillsets.get(n["skill_set_id"], []) if n else []
    full.append((r["id"], r["chara_id"], text.get((6, r["chara_id"]), ""),
                 r["turn"], r["race_program_id"],
                 text.get((28, p["race_instance_id"]), "") if p else "",
                 p["month"] if p else None, p["half"] if p else None,
                 r["rival_chara_id"], text.get((6, r["rival_chara_id"]), "") or (text.get((59, n["mob_id"]), "") if n else ""),
                 r["single_mode_npc_id"], n["skill_set_id"] if n else None,
                 n["speed"] if n else None, n["stamina"] if n else None,
                 n["pow"] if n else None, n["guts"] if n else None,
                 n["wiz"] if n else None,
                 n["motivation_min"] if n else None, n["motivation_max"] if n else None,
                 r["condition_type"], r["rival_flag_id"], r["frame_order"],
                 "、".join(s[2] for s in skills), len(skills), n["mob_id"] if n else None))
    for sid, lv, name, rar, desc in skills:
        skill_rows.append((r["id"], r["chara_id"], r["turn"], r["race_program_id"],
                           r["rival_chara_id"], r["single_mode_npc_id"],
                           n["skill_set_id"], sid, name, lv, rar, desc))

db = sqlite3.connect(DB)
db.executescript("""
DROP TABLE IF EXISTS rival_full; DROP TABLE IF EXISTS rival_skills;
CREATE TABLE rival_full(rival_row_id INT PRIMARY KEY, chara_id INT, chara_jp TEXT,
  turn INT, race_program_id INT, race_jp TEXT, month INT, half INT,
  rival_chara_id INT, rival_jp TEXT, npc_id INT, skill_set_id INT,
  speed INT, stamina INT, pow INT, guts INT, wiz INT,
  motivation_min INT, motivation_max INT, condition_type INT,
  rival_flag_id INT, frame_order INT, npc_skills TEXT, skill_count INT, mob_id INT);
CREATE TABLE rival_skills(rival_row_id INT, chara_id INT, turn INT,
  race_program_id INT, rival_chara_id INT, npc_id INT, skill_set_id INT,
  skill_id INT, skill_jp TEXT, skill_level INT, rarity INT, desc_jp TEXT);
CREATE INDEX idx_rival_full_chara ON rival_full(chara_id,turn);
CREATE INDEX idx_rival_skills_skill ON rival_skills(skill_jp);
CREATE INDEX idx_rival_skills_chara ON rival_skills(chara_id);
""")
db.executemany("INSERT INTO rival_full VALUES(%s)" % ",".join("?" * 25), full)
db.executemany("INSERT INTO rival_skills VALUES(%s)" % ",".join("?" * 12), skill_rows)

# 回填旧 rivals.npc_skills（多重集：同键多行技能可能不同，按出现顺序配）
pool = collections.defaultdict(list)
for f in full:
    pool[(f[1], f[3], f[9])].append(f[22]); pool[(f[1], f[3], None)].append(f[22]) if f[8]==0 else None
fixed = 0
for rowid, cid, turn, rival in db.execute(
        "SELECT rowid,chara_id,turn,rival_jp FROM rivals").fetchall():
    lst = pool.get((cid, turn, rival))
    if lst:
        db.execute("UPDATE rivals SET npc_skills=? WHERE rowid=?", (lst.pop(0), rowid))
        fixed += 1
db.commit()

# 网站分片：每角色加 rival_details（turn/比赛/强敌/面板/技能名）
by_chara = collections.defaultdict(list)
for f in full:
    by_chara[f[1]].append(dict(turn=f[3], race=f[5], rival=f[9], rival_id=f[8],
        panel=[f[12], f[13], f[14], f[15], f[16]] if f[12] is not None else None,
        skills=f[22].split("、") if f[22] else [], cond=f[19]))
for cid, details in by_chara.items():
    p = ROOT / f"docs/data/{cid}.json"
    if p.exists():
        d = json.loads(p.read_text()); d["rival_details"] = details
        p.write_text(json.dumps(d, ensure_ascii=False))
db.close()
print(f"rival_full={len(full)} rival_skills={len(skill_rows)} "
      f"旧rivals回填={fixed} 育成马娘={len(by_chara)} "
      f"有技能行={sum(1 for f in full if f[23])} 无面板行={sum(1 for f in full if not f[23])}")
