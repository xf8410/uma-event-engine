# 赛马娘事件引擎（日服）

介绍更新于2026-12-26。

## 这是什么

把同名角色的全部育成资料放一个目录：马娘原皮/换皮衣装、SSR/SR/R 支援卡、
事件、目标比赛、隐藏事件、强敌/宿敌。目的不是一次做完，是慢慢补全：
先把 master 里能定版的全部对齐，服务端下发的奖励数值靠真机采集逐条填，
社区 Wiki 数值只作候选对照，不冒充定版。

## 怎么看（网站，热加载快查）

- 网站：`docs/index.html`（GitHub Pages 开 `docs/` 目录）。
- 首屏只加载角色索引 `docs/data/index.json`；点哪个角色，才热加载
  `docs/data/<chara_id>.json` 那一份分片，不一次下载几万条。
- 搜索支持中文名、日文名、编号，如「东海帝王」。

## 怎么查（引擎，SQLite 不用大 JSON）

几万条数据不用 JSON 全量加载，主库是 `data/event_engine.sqlite`（带索引）：

```bash
python3 engine/query.py 东海帝王
python3 engine/query.py 1003
python3 engine/query.py --skill ライトニングステップ
python3 engine/query.py --event 大食い
python3 engine/query.py --hidden 东海帝王   # 隐藏事件（社区候选）
python3 engine/query.py --watch 东海帝王   # 热加载：库文件一更新自动重查
```

## 目录结构

- `characters/<chara_id>/README.md`：一个角色一个目录。
  例：`characters/1003/` 是东海帝王，马娘 3 张衣装 + 支援卡 SSR/SR/R 同目录。
- `data/event_engine.sqlite`：主库，表有 characters / uma_cards / uma_skills /
  support_cards / support_hints / events / target_races / rivals / hidden_events。
- `docs/`：网站与热加载分片。
- `tools/build.py`：从本地 master 提取物重建全部产物（输入不入仓）。
- `docs/GAPS.md`：缺口与证据口径，什么定版、什么候选、什么未知。

## 现在有什么（2026-12-26 实数）

- 角色 156 个目录；马娘卡 278 张（固有 + 初始3 + 觉醒解锁，含技能Pt）；
  支援卡 572 张（SSR322/SR102/R148，额外启发池技能/属性）；
  事件 20,857 条（共享/衣装独占/支援/系统，含 story_id）；
  目标比赛 145 条路线；宿敌 7,370 条；隐藏事件 76 条（社区候选）。

## 还缺什么（不编）

- 事件选项奖励（属性/体力/技能Pt/技能提示/金技能）：服务端下发，
  master 里没有数值，待真机 event-reward 采集按 story_id 填。
- 支援卡卡面固有效果、连续事件选错中断：同上待采集/Wiki 候选对账。
- 目标比赛育成内属性/Pt、打强敌额外 Pt 与技能折扣：服务端未知。
- 隐藏事件现行全量约 160 条，现只有 76 条候选。
- Wiki 已总结（GameTora/神ゲー/Wikiru/GameWith/Game8 等），数值全标候选，
  冲突样本（如小栗帽大胃王体力三值）不合并，待采集定版。
- utool/utools：之前看的是赛道几何抓取（140 赛道），不是事件数据，
  不能拿来填事件奖励。

数据来源：日服 master 实物提取 + 社区 Wiki 候选。角色与技能版权归 Cygames，同人非商用研究。
