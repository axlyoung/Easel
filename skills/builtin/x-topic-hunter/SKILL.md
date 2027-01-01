---
name: x-topic-hunter
description: >-
  给 X 中文区选题：看每日跨平台清单和 X榜单，找出今天什么话题在爆，再回国内平台找写得透的对标文，给 1 到 3 条候选，
  每条带来源、角度、争议点和禁区判定。当用户说“X 今天发什么/X 选题/看 X榜单/X 中文区在聊什么/找对标文/X 爆款”时使用。
  边界：英文 AI 选题用 skill-global-creator，国内平台热榜用 skill-trending-topics。只读，不发帖。
layer: discover
---

# X 选题（中文区）

> 一边看 X 中文区今天什么在爆，一边看用户的赛道和发过什么。这里只标数字、给角度，选哪条由用户定。

国内写透的题，X 中文区很多人没见过。所以先看 X 在热什么，再回国内找写得最透的那篇，提取事实重新写。

## 数据源

命令都在项目根运行，只读公开页面，不用账号。两个脚本都会先筛掉禁区话题和发过的相近内容，加 `--show-banned` 能看到拦了什么、为什么。

**每日跨平台清单**：八十多个源，几个平台同时在聊的排前面

```bash
python skills/builtin/x-topic-hunter/scripts/x_feed.py --n 10 --hours 48 --group AI,科技,海外 --posted outputs/_analytics/publish-log.json
```

**X榜单公开榜**：X 中文区自己的数据

```bash
python skills/builtin/x-topic-hunter/scripts/x_rank.py --board all --n 10 --posted outputs/_analytics/publish-log.json
```

| 榜 | 拿到什么 |
|---|---|
| `posts` | 24 小时最火推文：每小时曝光、作者、链接 |
| `words` | 中文区在聊什么：帖数、人数、曝光、升温还是退烧 |
| `articles` | 近 7 天收藏最多的长文，`--zone cn` 中文区，`global` 海外区 |
| `global` | 海外热门推文 |

**X榜单可能拒绝脚本访问（403）。** 遇到就停，不换身份、不绕过：请用户在浏览器打开 `https://xbangdan.com/words/`，把标题贴过来或截图，其余步骤照旧；用户没空就只用每日清单，并说明这次没看 X榜单。

## 固定顺序

1. **定赛道**：读画像的 `identity.md` 和 `platforms.md`，没有才问。
2. **看什么热**：跑上面两条命令。只回答「今天跟哪个方向、用什么形态」。
3. **找对标文**：拿这个方向去公众号、知乎、B 站、头条、小红书搜，找写得最透、数据最硬的一篇。存下标题、链接、正文要点。
4. **过滤**：禁区 → 时效 → 是不是用户的赛道 → 是否发过。细则见 `references/topic-filter.md`。
5. **出候选**：1 到 3 条，格式见下。
6. **用户选一条**，连对标文交给 `x-style-rewrite` 写；画像没有 `voice/` 就交给 `skill-x-publisher`。一条都不要就再找一轮，不硬推。

## 输出

```
候选 1 ｜ X 上热的方向：… ｜ 来自：哪个榜
对标文：标题 + 链接
摘要：一句话
角度：用户能加的判断
争议点：结尾那个具体问题
禁区：过
```

最后一句：「选哪条，或者都不要。」要接着用的候选写进 `outputs/<主题>/brief.md`。

## 铁律

- 只读，不发帖、不回复、不点赞。
- 时政、地缘、选举、战争、宗教、民族，多热都跳过。
- 不拿热搜自动发帖，X 把这种做法算作垃圾内容。
- 对标文只取事实和数据，不照搬句子。**别人的图和视频默认不能直接用**，用自己的截图、自制图，或确认授权。
- 数字原样报，说得出来源。算法权重见 `references/algorithm-notes.md`，没核实的不当事实讲。

## 参考文件

| 什么时候读 | 读哪个 |
|---|---|
| 各榜单和清单有什么字段 | `references/sources.md` |
| 禁区、时效、去重怎么判 | `references/topic-filter.md` |
| 算法权重的出处，哪些没核实 | `references/algorithm-notes.md` |
