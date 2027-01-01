# Easel SKILL 元数据

| 字段 | 值 |
|------|-----|
| **SKILL 名称** | x-topic-hunter |
| **所属层** | discover |
| **来源** | 改自 [adsorgcn/WorkBuddy](https://github.com/adsorgcn/WorkBuddy) 的「X运营专家」选题技能（Copyright (c) 2026 iLang Inc.，MIT，全文见 [LICENSE](LICENSE)） |
| **功能描述** | 读每日跨平台清单和 X榜单公开榜，给 X 中文区出选题候选 |
| **核心脚本** | `scripts/x_rank.py`、`scripts/x_feed.py`，只用标准库，只读公开页面 |
| **自包含** | 是，需要能访问 xbangdan.com 和 GitHub |

## 和原版的区别

- 去重改读 Easel 的 `outputs/_analytics/publish-log.json`。
- 去掉付费 MCP 和定时 Agent 的说明。
- 原版允许直接拿对标文的图和视频，这里改成默认不用，除非确认授权。
- X榜单 2027-01-02 实测拒绝脚本访问（403），所以以每日清单为主，没有接进热点雷达网页。
