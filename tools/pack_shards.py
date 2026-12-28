#!/usr/bin/env python3
"""主库分片打包：gzip(mtime=0, level=9) 后按 8MiB 切 .gz.partNN，
同步 data/manifest.json（表行数/列名/库哈希/分片清单）、data/schema.sql、
tools/unpack_data.py 的期望哈希。旧表不删；本地原库不删。
用法：python3 tools/pack_shards.py
"""
import gzip, hashlib, json, re, sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data/event_engine.sqlite"
SHARD = 8 * 1024 * 1024  # 8MiB/片，低于 20MB 上限


def main():
    raw = DB.read_bytes()
    db_sha = hashlib.sha256(raw).hexdigest()
    gz = gzip.compress(raw, compresslevel=9, mtime=0)
    parts = []
    for i in range(0, len(gz), SHARD):
        chunk = gz[i:i + SHARD]
        name = f"event_engine.sqlite.gz.part{i // SHARD:02d}"
        (ROOT / "data" / name).write_bytes(chunk)
        parts.append({"path": f"data/{name}", "bytes": len(chunk),
                      "sha256": hashlib.sha256(chunk).hexdigest()})
    # 清掉超出新片数的旧分片名只做提示，不自动删（防误删，人工确认）
    stale = sorted(p.name for p in (ROOT / "data").glob("event_engine.sqlite.gz.part*")
                   if p.name not in {Path(x["path"]).name for x in parts})
    if stale:
        print("警告：存在超出新片数的旧分片，未删除，请人工确认:", stale)

    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    tables = {}
    for (t,) in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"):
        tables[t] = {
            "rows": conn.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0],
            "columns": [r[1] for r in conn.execute(f"PRAGMA table_info({t})")],
        }
    schema = "\n\n".join(
        r[0].rstrip(";") + ";" for r in conn.execute(
            "SELECT sql FROM sqlite_master WHERE sql IS NOT NULL ORDER BY type DESC, name"))
    (ROOT / "data/schema.sql").write_text(schema + "\n", encoding="utf-8")

    mp = ROOT / "data/manifest.json"
    m = json.loads(mp.read_text(encoding="utf-8"))
    m["version"] = "2026-12-29"
    m["database_sha256"] = db_sha
    m["database_bytes"] = len(raw)
    m["database_gzip_bytes"] = len(gz)
    m["shard_bytes"] = SHARD
    m["database_parts"] = parts
    m["tables"] = tables
    mp.write_text(json.dumps(m, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    up = ROOT / "tools/unpack_data.py"
    txt = up.read_text(encoding="utf-8")
    txt = re.sub(r'("data/event_engine\.sqlite": ")[0-9a-f]{64}(")',
                 rf"\g<1>{db_sha}\g<2>", txt)
    up.write_text(txt, encoding="utf-8")

    print(f"db {len(raw)} sha256 {db_sha}")
    print(f"gzip {len(gz)} parts {len(parts)} x<={SHARD}")
    for t in ("story_lines", "story_line_choices", "reward_alignment"):
        print(t, tables[t]["rows"])


if __name__ == "__main__":
    main()
