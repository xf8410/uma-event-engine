# CDN 新卡核查 2026-12-28

## 官方 CDN 实拉（旧入口）
- root `ZQFWDCIVBSFX3CQRW6QLC2SY7BCYN6N5`，Last-Modified 2026-12-02，77 字节，未变。
- Android `O2EW4RGJ76C5URHAFNKMTAAF5SXJDDX5`；master 分类 `PKCLK4ES5WA7M47575UEHXSS37N7RWAY`，master.mdb.lz4 hash `3EQSEFSGIP4UMP5EBDQTJ3QCMVMQ2J4N`、15,578,998 字节，与 2026-12-22 本地一致。
- story 分类 `UJ2YTVQ3EECEUIJ2XTRRQFAY6K4FMLYV`，58,951 条，未变。
- 结论：旧入口仍是 12-02 快照，没有 12-28 新卡。新 root 公开来源未找到；不发包、不签名、不登录的前提下，需已更新客户端本地 meta/manifest 或公开新 root 才能增量下载 master+story。旧数据未删。

## 新卡 ID（GameTora 公开数据 2026-12-28 批次）
- 30329 葛城王牌 [紅蓮を纏いて] SSR 耐力
- 30330 目白光明 [春待月、恵風吹きて] SSR 智力
- 30331 鹤丸刚志 [ゆく年くる年、健やかに] SSR 智力（活动配布）
- 来源：https://gametora.com/loc/umamusume/support_cards.json

## 入库
- support_cards 新增 30329/30330/30331，共 575 行。
- 目白光明连续事件候选 8 行补 card_id=30330；story_id 按既有规律 83+card_id+001..003 推定为 830330001/002/003，标候选待 CDN 定版，不冒充实物。
- 葛城王牌/鹤丸刚志连续事件标题与奖励仍待日服 Wiki 逐卡抄或 CDN 新包定版。
