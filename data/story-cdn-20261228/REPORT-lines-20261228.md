# story 全部对话逐句提取 + Wiki 奖励对齐报告（2026-12-28）

## 逐句提取

- 工具改动：`tools/extract_story_cdn.mjs` 不再只数 text_lines。
  文本对象在 SerializedFile 里的存放顺序不是剧情顺序；剧情顺序以主对象
  BlockList 为准（BlockIndex 先后 + 块内 TextTrack.ClipList 的 PathID 先后，
  PathID 用 64 位字符串防精度丢失）。每句保留 speaker/text/chara_id/
  next_block/difference_type/flag，选项点（check event）带 prompt_index
  （剧情顺序编号）与每个选项的 choice_index/next_block/loop_exit_next_block。
  未被块引用的文本对象保留为 block_index=-1（实测 0 条），缺失引用 0。
- 全量重提取：16,916 育成事件全部成功，失败 0，约 860MB bundle。
  原始 `story-lines.jsonl` 约 200MB（本地，未推 GitHub）。
- 入库新表（旧表 story_cdn_events/story_choices 未删未改）：
  `story_lines` 580,696 行（=旧表 text_lines 合计，逐项对上）、
  选项点 74,732（is_choice_prompt=1）、`story_line_choices` 110,432 行
  （=旧 story_choices 行数）。prompt_index 与 block_index 顺序违例 0。
- 样例 story 400000001「たづなさんの育成アドバイス」12 句全序：
  block0 空行 → 1 モノローグ → 2-3 駿川たづな → 4 选项点0「頑張ります！」
  → 5-8 对话 → 9 选项点1「はい……！！」→ 10-11 结尾 next_block=-1。
  注意旧 story_choices 的 prompt 顺序是存放顺序（はい 在前），
  新表 prompt_index 是剧情顺序（頑張ります 在前），两者不要混用。

## Wiki 奖励候选对齐（tools/align_wiki_rewards.py）

对齐键：story_id + 标题 + 选项前对话 + 选项文字 + 顺序位置。
真玩家选项判定：DifferenceType=0 多选且各选项 next_block 不同；
dt 1/2 与同 next_block 的 dt0 多选是语气变体（ぞ/よ、君/ちゃん版重复
选项点按选项文+next_block 全同合并为一个逻辑选项点）。
(上)/(中)/(下) 按顺序位置对齐（上=第一个、中=中间、下=最后一个），
模板 choice_index 与实际顺序不符时在 detail 注明。
冲突候选只标位置不合并奖励；多义每个可能位置一行并列。

结果（候选 5,155 条）：
- 唯一对齐 5,019 条，对齐率 97.4%
  - aligned_position 1,725 / aligned_text 1,293 /
    aligned_no_choice_result 1,188 / aligned_no_choice 813
- 未唯一对齐 136 条：
  - ambiguous_text_multi 56（同文选项多处，如小栗帽大胃王，位置并列）
  - unaligned_no_multi_prompt 43（如夏合宿部分角色 Wiki 标上/下但
    story 无真分支；新年の抱負部分角色只有 2 选项却套了中模板）
  - unaligned_text_not_found 26
  - ambiguous_no_choice_label 6
  - screenshot_unknown 5（见下）
- 截图不明 8 条：3 条事件无真分支选项点，已按无选项对齐
  （リフレッシュ完了/日々のお世話ッ！/メカウマ娘メンテナンス完了！）；
  5 条列出全部可能位置并列不猜（また未来で。2 条各 3 个位置含语气
  变体、跳ねっかえりエール 2 个、恐怖への旅路 2 个、レース勝利！3 个）。
- 对齐表 `reward_alignment` 与候选原表分开，候选原表未改。

## 未完成明说

- 2026-12-29 已分片推公开仓：主库 159,121,408 字节 gzip 后
  52,086,417 字节，按 8MiB 切 7 片 `data/event_engine.sqlite.gz.part00..06`，
  片数/每片哈希/表行数见 `data/manifest.json`，打包工具
  `tools/pack_shards.py`，拼回校验 `tools/unpack_data.py`。
  原始 story-lines.jsonl（200MB）不入仓，逐句数据以主库
  story_lines/story_line_choices 表为准；网站 docs/data 角色分片不含逐句，
  逐句走主库/API 热查。
- 奖励数值仍是 Wiki 候选，对齐只解决「哪条奖励对应哪个选项位置」，
  不把候选升定版；未对齐 136 条保留原样待真机采集/逐卡核对。
