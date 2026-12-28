"""赛马娘事件引擎 AI 可调用入口（日服）。

from uma_event_engine import EventEngine
eng = EventEngine()
eng.character("东海帝王"); eng.event("また未来で。"); eng.rival("トランセンド")
eng.hidden("东海帝王"); eng.skill("ライトニングステップ"); eng.manifest()
全部返回 JSON 可序列化 dict/list。奖励候选标候选，不冒充定版。
"""
import gzip, json, sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = ROOT / "data/event_engine.sqlite"

def _ensure_db(path):
    """仓库存 gzip 分片（GitHub 放不下43MB主库）；首次调用自动拼回解压。"""
    if not path.exists():
        parts = sorted(path.parent.glob(path.name + ".gz.part*"))
        if parts:
            path.write_bytes(gzip.decompress(b"".join(p.read_bytes() for p in parts)))
    return path

class EventEngine:
    def __init__(self, db_path=None):
        self.db_path = _ensure_db(Path(db_path) if db_path else DEFAULT_DB)
        self._mtime = None; self._conn = None
    def db(self):
        m = self.db_path.stat().st_mtime
        if m != self._mtime:
            if self._conn: self._conn.close()
            self._conn = sqlite3.connect(f"file:{self.db_path}?mode=ro", uri=True)
            self._conn.row_factory = sqlite3.Row; self._mtime = m
        return self._conn
    def _rows(self, sql, args=()):
        return [dict(r) for r in self.db().execute(sql, args)]
    def _has(self, table):
        return bool(self.db().execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone())
    def manifest(self):
        p = ROOT / "data/manifest.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    def character(self, q):
        q = str(q); out = []
        for c in self._rows("SELECT * FROM characters WHERE chara_id=? OR name_zh LIKE ? OR name_jp LIKE ?",
                            (int(q) if q.isdigit() else -1, f"%{q}%", f"%{q}%")):
            cid = c["chara_id"]; c = dict(c)
            c["uma_cards"] = self._rows("SELECT * FROM uma_cards WHERE chara_id=?", (cid,))
            for card in c["uma_cards"]:
                card["skills"] = self._rows(
                    "SELECT kind,skill_name_jp,cost FROM uma_skills WHERE card_id=?", (card["card_id"],))
            c["support_cards"] = self._rows(
                "SELECT * FROM support_cards WHERE chara_id=? ORDER BY rarity DESC", (cid,))
            for s in c["support_cards"]:
                s["hints"] = self._rows(
                    "SELECT slot,gain,value FROM support_hints WHERE support_card_id=?",
                    (s["support_card_id"],))
            c["event_count"] = self.db().execute(
                "SELECT COUNT(*) FROM events WHERE chara_id=?", (cid,)).fetchone()[0]
            out.append(c)
        return out
    def event(self, q, limit=200):
        out = self._rows("SELECT story_id,chara_id,owner_type,title_jp,reward_status FROM events "
                         "WHERE title_jp LIKE ? OR CAST(story_id AS TEXT)=? LIMIT ?",
                         (f"%{q}%", str(q), int(limit)))
        for e in out:
            sid = e["story_id"]
            if self._has("story_choices"):
                e["story_choices"] = self._rows(
                    "SELECT prompt_index,speaker_jp,prompt_jp,choice_index,choice_jp,next_block,"
                    "difference_type,difference_flag FROM story_choices WHERE story_id=? "
                    "ORDER BY prompt_index,choice_index", (sid,))
            if self._has("event_reward_candidates"):
                e["reward_candidates"] = self._rows(
                    "SELECT choice_index,choice_jp,branch,rewards_jp,rewards_zh,source_name,"
                    "confidence,scenario_jp,scenario_zh,card_id,choice_known "
                    "FROM event_reward_candidates WHERE story_id=? ORDER BY choice_index,source_name", (sid,))
            if self._has("event_hint_candidates"):
                e["hint_candidates"] = self._rows(
                    "SELECT card_id,choice_index,branch,skill_jp,skill_zh,hint_lv,kind,source_name,confidence "
                    "FROM event_hint_candidates WHERE story_id=? ORDER BY choice_index,kind,skill_jp", (sid,))
        return out
    def story(self, q):
        """逐句对话（剧情顺序）+ 选项 + Wiki 奖励对齐位置。q=story_id 或标题。"""
        q = str(q)
        out = self._rows("SELECT story_id,title_jp FROM story_cdn_events "
                         "WHERE CAST(story_id AS TEXT)=? OR title_jp LIKE ? LIMIT 20",
                         (q, f"%{q}%")) if self._has("story_lines") else []
        for e in out:
            sid = e["story_id"]
            e["lines"] = self._rows(
                "SELECT block_index,clip_index,line_index,prompt_index,speaker_jp,"
                "text_jp,chara_id,text_type,next_block,difference_type,"
                "difference_flag,is_choice_prompt FROM story_lines WHERE story_id=? "
                "ORDER BY block_index,clip_index", (sid,))
            e["choices"] = self._rows(
                "SELECT block_index,clip_index,prompt_index,choice_index,choice_jp,"
                "next_block,loop_exit_next_block,difference_type,difference_flag "
                "FROM story_line_choices WHERE story_id=? "
                "ORDER BY prompt_index,choice_index", (sid,))
            if self._has("reward_alignment"):
                e["reward_alignment"] = self._rows(
                    "SELECT candidate_rowid,status,block_index,clip_index,prompt_index,"
                    "choice_index,choice_jp_aligned,detail FROM reward_alignment "
                    "WHERE story_id=? ORDER BY candidate_rowid", (sid,))
        return out
    def rival(self, q, limit=500):
        q = str(q)
        return self._rows(
            "SELECT chara_jp,turn,race_jp,rival_jp,speed,stamina,pow,guts,wiz,npc_skills,condition_type "
            "FROM rival_full WHERE chara_id=? OR chara_jp LIKE ? OR rival_jp LIKE ? OR race_jp LIKE ? "
            "ORDER BY chara_id,turn LIMIT ?", (int(q) if q.isdigit() else -1, f"%{q}%", f"%{q}%", f"%{q}%", int(limit)))
    def rival_skills(self, q, limit=500):
        return self._rows(
            "SELECT f.chara_jp,f.turn,f.race_jp,f.rival_jp,s.skill_id,s.skill_jp,s.skill_level,s.rarity,s.desc_jp "
            "FROM rival_skills s JOIN rival_full f ON f.rival_row_id=s.rival_row_id "
            "WHERE f.rival_jp LIKE ? OR s.skill_jp LIKE ? LIMIT ?",
            (f"%{q}%", f"%{q}%", int(limit))) if self._has("rival_skills") else []
    def hidden(self, q=""):
        return self._rows(
            "SELECT c.name_zh,c.name_jp,h.event_jp,h.condition_zh,h.rewards_zh,h.confidence "
            "FROM hidden_events h JOIN characters c ON c.chara_id=h.chara_id "
            "WHERE c.name_zh LIKE ? OR c.name_jp LIKE ? OR h.event_jp LIKE ?",
            (f"%{q}%", f"%{q}%", f"%{q}%"))
    def skill(self, q):
        return {"uma": self._rows(
                    "SELECT u.card_name_jp,s.kind,s.skill_name_jp,s.cost FROM uma_skills s "
                    "JOIN uma_cards u ON u.card_id=s.card_id WHERE s.skill_name_jp LIKE ?", (f"%{q}%",)),
                "support_hint": self._rows(
                    "SELECT c.name_jp,c.rarity,h.slot,h.gain,h.value FROM support_hints h "
                    "JOIN support_cards c ON c.support_card_id=h.support_card_id WHERE h.gain LIKE ?", (f"%{q}%",))}

__all__ = ["EventEngine", "DEFAULT_DB"]
