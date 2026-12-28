# AI 调用说明（2026-12-29）

## Python 直接调用（模拟器复用首选）

```python
from uma_event_engine import EventEngine
eng = EventEngine()                      # 默认 data/event_engine.sqlite，只读、热加载
eng.character("东海帝王")                 # 角色+衣装+支援卡+启发+事件数
eng.event("また未来で。")                 # 事件+CDN选项+日服Wiki奖励候选+小/金技能提示候选
eng.event(501087802)                     # 也可按 story_id
eng.rival("トランセンド")                 # 强敌：育成马娘×回合×比赛×面板×技能串
eng.rival_skills("トランセンド")          # 强敌逐技能行
eng.hidden("东海帝王")                    # 隐藏事件候选
eng.skill("ライトニングステップ")          # 马娘技能/支援启发反查
eng.story(501087802)                     # 逐句对话(剧情顺序)+选项+奖励对齐位置
eng.manifest()                           # 表行数、列名、库哈希、证据口径
```

全部返回 JSON 可序列化 dict/list，无第三方依赖（标准库 sqlite3）。
主库在仓库里是 gzip 分片，首次调用自动解压拼回，哈希见 manifest。

## CLI（JSON 输出，给其他 AI/脚本）

```bash
python3 -m uma_event_engine --json story 501087802
python3 -m uma_event_engine --json manifest
python3 -m uma_event_engine --json character 东海帝王
python3 -m uma_event_engine --json event また未来で。
python3 -m uma_event_engine --json rival トランセンド
python3 engine/query.py --event 大食い   # 旧入口保留兼容
```

## 数据口径（调用方必须遵守）

- 定版：master 实物（角色/卡/事件本体/强敌面板技能）、CDN story 选项文本与分支。
- 候选：`event_reward_candidates`（5155 行）、`event_hint_candidates`（66 行）、
  隐藏事件——只抄日服 Wiki，冲突并列不合并，衣装事件按剧本分开，
  截图选项不明标 `choice_known=0`。模拟器用候选时必须标候选，不得当定版。
- 未知：服务端下发的奖励数值定版、事件触发概率、打强敌额外 Pt/折扣——库里没有，不编。
- `story_lines` 580,696 句为 CDN story 实物逐句（prompt_index 是剧情顺序，
  与旧 `story_choices` 存放顺序不要混用）；`reward_alignment` 只标奖励候选
  对应哪个选项位置，数值仍候选不升定版。
- 表结构见 `data/schema.sql`，行数与哈希见 `data/manifest.json`。
