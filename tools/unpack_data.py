#!/usr/bin/env python3
"""把仓库里的 .gz.partNN 分片拼回原始大文件（主库/选项jsonl），校验 SHA-256。
GitHub blob 接口放不下 43MB 主库，故仓库存 gzip 分片，本地原文件不删。
用法：python3 tools/unpack_data.py
"""
import gzip, hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGETS = {
    "data/event_engine.sqlite": "8b3fe2dbe5c078846fc006e68dee4eb0e7c7cc82f98700e9855e2d1f972ad23b",
    "data/story-cdn-20261228/story-choices.jsonl": "e974c0f86446004d75a1ba2b600556e53892b91b4224d81e4f7326ddc1f47f0b",
}

def unpack(rel, expect_sha):
    dst = ROOT / rel
    if dst.exists() and hashlib.sha256(dst.read_bytes()).hexdigest() == expect_sha:
        print(rel, "已存在且哈希一致，跳过"); return
    parts = sorted(dst.parent.glob(dst.name + ".gz.part*"))
    if not parts: raise SystemExit(f"缺分片 {rel}.gz.part*")
    raw = gzip.decompress(b"".join(p.read_bytes() for p in parts))
    sha = hashlib.sha256(raw).hexdigest()
    if sha != expect_sha: raise SystemExit(f"{rel} 哈希不一致 {sha} != {expect_sha}")
    dst.write_bytes(raw); print(rel, len(raw), "解压完成，哈希一致")

if __name__ == "__main__":
    for rel, sha in TARGETS.items(): unpack(rel, sha)
