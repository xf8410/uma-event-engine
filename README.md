# 赛马娘事件引擎（日服）

介绍更新于2026-12-29。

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

## 怎么查（AI 可调用，模拟器复用）

```python
from uma_event_engine import EventEngine
eng = EventEngine()
eng.character("东海帝王"); eng.event("また未来で。"); eng.rival("トランセンド")
eng.hidden("东海帝王"); eng.skill("ライトニングステップ"); eng.manifest()
```

```bash
python3 -m uma_event_engine --json event また未来で。
python3 engine/query.py --event 大食い   # 旧入口兼容
python3 engine/query.py --watch 东海帝王 # 热加载
```

完整说明 `docs/API.md`，目录 `docs/DIRECTORY.md`，表行数/哈希 `data/manifest.json`，
表结构 `data/schema.sql`。主库 `data/event_engine.sqlite`（仓库存 `.gz.partNN` 分片，首次调用自动解压；或跑 `python3 tools/unpack_data.py`）。

## 目录结构

- `characters/<chara_id>/README.md`：一个角色一个目录。
  例：`characters/1003/` 是东海帝王，马娘 3 张衣装 + 支援卡 SSR/SR/R 同目录。
- `uma_event_engine/`：AI 可调用 Python 包；`data/event_engine.sqlite`：主库，表有
  characters / uma_cards / uma_skills / support_cards / support_hints / events /
  target_races / rivals / rival_full / rival_skills / hidden_events /
  hidden_event_candidates / event_reward_candidates / event_hint_candidates /
  story_cdn_events / story_choices / story_lines / story_line_choices /
  reward_alignment。
- `docs/`：网站与热加载分片。
- `tools/build.py`：从本地 master 提取物重建全部产物（输入不入仓）。
- `docs/GAPS.md`：缺口与证据口径，什么定版、什么候选、什么未知。

## 现在有什么（2026-12-28 实数）

- 角色 156 个目录；马娘卡 278 张；支援卡 572 张（SSR322/SR102/R148）；
  事件 20,857 条；目标比赛 1,716 行；强敌 7,370 行 + 强敌技能 37,409 行；
  CDN story 16,916 条、选项 110,432 行、逐句对话 580,696 句
  （选项点 74,732、剧情顺序）、Wiki 奖励对齐 5,219 行（唯一对齐 5,019/5,155）；
  日服 Wiki 奖励候选 5,155 行、小/金技能提示候选 66 行；
  隐藏事件 76 条 + 候选 157 条（社区候选，未定版）。

## 还缺什么（不编）

- 事件选项奖励：共通/隐藏/大胃王冲突已照日服 Wiki 抄入标候选（只日服不抄国服，
  冲突并列不合并，见 REPORT-wiki-jp-rewards-20261228.md）；逐卡事件仍待逐卡抄/真机采集。
  截图日志奖励不知选上选下时选项标不明，衣装事件按剧本分开记。
- 支援卡卡面固有效果、连续事件选错中断：同上待采集/Wiki 候选对账。
- 目标比赛育成内属性/Pt、打强敌额外 Pt 与技能折扣：服务端未知。
- 隐藏事件现行全量约 160 条，现只有 76 条候选。
- Wiki 已总结（GameTora/神ゲー/Wikiru/GameWith/Game8 等），数值全标候选，
  冲突样本（如小栗帽大胃王体力三值）不合并，待采集定版。
- utool/utools：之前看的是赛道几何抓取（140 赛道），不是事件数据，
  不能拿来填事件奖励。

## CDN story 自提取（2026-12-28）

自己从官方 CDN storytimeline 提取，不抄小黑板仓库：育成事件
16,916 个 story_id 全覆盖，有选项事件 13,485 条、选项行 110,432、
多选提示 29,422。工具 `tools/extract_story_cdn.mjs` +
`tools/import_story_cdn.py`，报告 `data/story-cdn-20261228/REPORT.md`。
标题/选项/分支定版；**奖励效果不在 story 里**，仍服务端下发待采集/Wiki 候选。
逐句对话 `story_lines`（580,696 句）+ `story_line_choices`（110,432 行）+
`reward_alignment`（5,219 行）已入主库，2026-12-29 随主库 gzip 8MiB 分片
（7 片）推公开仓，报告 `data/story-cdn-20261228/REPORT-lines-20261228.md`；
查法 `eng.story(story_id)` / `python3 -m uma_event_engine --json story <story_id>`。

数据来源：日服 master 实物提取 + CDN story 自提取 + 社区 Wiki 候选。角色与技能版权归 Cygames，同人非商用研究。
