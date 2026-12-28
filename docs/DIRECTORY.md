# 目录说明（2026-12-29）

```
uma-event-engine/
├── README.md                  总说明与实数
├── uma_event_engine/          AI 可调用 Python 包（__init__ API + __main__ CLI）
├── engine/query.py            旧快查入口（兼容保留，--watch 热加载）
├── data/
│   ├── event_engine.sqlite.gz.partNN  主库分片（gzip 8MiB/片共7片，首次调用自动解压；156角色/20857事件/580696逐句/110432选项/7370强敌）
│   ├── manifest.json          表行数、列名、库 SHA-256、入口、证据口径
│   ├── schema.sql             全部表结构
│   ├── wiki-jp-20261228/      日服 Wiki 奖励/小技能抄录输入（候选）
│   ├── story-cdn-20261228/    CDN story 自提取报告与选项 jsonl
│   └── rival-20261228/        强敌全量表 csv
├── characters/<chara_id>/     一个角色一个目录（衣装+支援卡同目录）
├── docs/
│   ├── index.html + data/     网站（首屏索引、点角色热加载分片）
│   ├── API.md                 AI 调用说明
│   ├── DIRECTORY.md           本文件
│   └── GAPS.md                缺口与证据口径
├── tools/                     重建/导入工具（build、Wiki导入、story提取、强敌导入）
└── REPORT-*.md                2026-12-28 各线报告（奖励/连续小技能/赛后Pt/强敌）
```

模拟器复用：`from uma_event_engine import EventEngine`，见 `docs/API.md`。
