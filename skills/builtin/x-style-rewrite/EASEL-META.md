# Easel SKILL 元数据

| 字段 | 值 |
|------|-----|
| **SKILL 名称** | x-style-rewrite |
| **所属层** | produce |
| **来源** | 自研；X 的文案结构整理自 [adsorgcn/WorkBuddy](https://github.com/adsorgcn/WorkBuddy) 的「X运营专家」（iLang Inc.，MIT） |
| **功能描述** | 对照画像里的风格原文写稿，逐句检查，只重写不像的句子 |
| **核心脚本** | `scripts/style.py`，只用标准库，不联网 |
| **自包含** | 是 |

## 设计说明

- 结构和说法分开：媒体规则管结构，风格原文管说法。加媒体只加一份规则文件。
- 风格放在 `profiles/<画像>/voice/`。`easel/persona.py` 会把画像第一层的 `.md` 拼进每轮对话，所以脚本拒绝写在第一层。
- X 的发布、节奏和查重仍由 `skill-x-publisher`、`skill-x-reply`、`cadence_gate.py` 负责，没有搬「X运营专家」的发帖和巡查脚本，避免两套规则并存。
