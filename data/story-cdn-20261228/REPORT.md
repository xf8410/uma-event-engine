# CDN story 自提取报告（2026-12-28）

自己从官方 CDN story 提取，不去小黑板仓库抄 events.br。

## 做法

1. root manifest → Android 平台 manifest → story 分类 manifest（58,951 条）。
2. 育成事件 story_id 全集取自本地 master `single_mode_story_data`
   distinct story_id = 16,916，manifest 中 storytimeline 全部命中。
3. 逐包下载 `storytimeline_<story_id>`（合计约 860MB），自研解密后
   只解析带 `ChoiceDataList` 的文本对象与带 `Title/StoryId` 的主对象。
4. 工具：`tools/extract_story_cdn.mjs`（断点续跑、失败行不算完成）；
   导入：`tools/import_story_cdn.py`。

## 结果（实数）

- story_cdn_events：16,916 条（全覆盖，1 条首抓失败已补抓成功，
  jsonl 里保留那行失败记录，导入去重后无缺失）。
- 有选项提示的事件：13,485 条；提示总数 74,732；
  其中多选（≥2 选项）提示 29,422；选项行 110,432。
- 空标题 9 条；标题与 master 事件名不一致 191 行
  （多为 timeline 标题带副标题/表记差，如「デビュー戦の後に・めざすは日本一！」
  vs master「デビュー戦の後に」，两边都保留不覆盖）。
- 入库表：`story_cdn_events`、`story_choices`
  （story_id/prompt_index/speaker_jp/prompt_jp/choice_index/choice_jp/
  next_block/difference_type/difference_flag）。
- 查询：`python3 engine/query.py --event 密着取材` 已带出 story_choices。

## 口径（重要）

- 标题、选项文本、分支 NextBlock、DifferenceType/Flag 是 CDN story
  实物定版。
- **选项奖励效果不在 story timeline 里**：抽查文本对象无属性/体力/Pt
  效果文本，master 也无奖励数值表。效果仍是服务端下发
  （get_choice_reward），靠真机采集或日服 Wiki 候选填，
  本表不含效果、不编数值。小黑板 events.br 里的效果来自其
  观测聚合，不是 story 本体。
- 单选项提示多为剧情推进点击，不等于玩家抉择；多选提示才是
  真分支。DifferenceType 非 0 的选项是条件差分分支
  （如编成有无），与玩家选项分开看。
