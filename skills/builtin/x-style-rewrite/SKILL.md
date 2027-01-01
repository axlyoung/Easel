---
name: x-style-rewrite
description: >-
  按用户本人的固定文风写稿：对照画像里的风格原文，把选好的文案写成 X 帖子、微头条、头条文章或英文 YouTube 口播稿，
  逐句检查，只重写不像的句子。当用户说“按我的风格写/用我的文风/写成微头条/写 YouTube 口播/改写这篇/建立我的风格/
  这几句不像我”时使用。边界：套通用风格用 style-transfer，润色用 text-polisher，发 X 用 skill-x-publisher。只写稿，不发布。
layer: produce
---

# 按我的风格写

> 不在原文案上改词。先拆成事实清单，丢开它的句子，再按目标媒体的结构、用风格原文的说法重新写。

## 分工：帖子怎么搭听媒体规则，每句话怎么说听风格原文

**媒体规则**管长度、开头、节奏、结尾，一个媒体一份文件：

| 媒体 | 规则文件 | 成稿 |
|---|---|---|
| X（默认） | `references/media/x.md` | `outputs/<主题>/x.md` |
| 微头条 | `references/media/weitoutiao.md` | `outputs/<主题>/weitoutiao.md` |
| 头条文章 | `references/media/toutiao.md` | `outputs/<主题>/toutiao.md` |
| YouTube 横屏长视频口播（英文） | `references/media/youtube.md` | `outputs/<主题>/script.txt` 等 |
| YouTube 的 GitHub AI 项目评测（英文） | `references/media/youtube-repo.md` | 同上 |

用户没说媒体就按 X。要的媒体没有文件，先问用户要规则，照已有文件的格式新建一份，不自己编。同一篇要发几个媒体，提取一次事实，每个媒体各写一稿，不拿一稿改长改短。

**风格原文**管每句话的说法：用词、口头语、句式、语气、标点、先说什么后说什么。所有媒体共用，钩子和结尾也用它的口气说。两边冲突时，结构听媒体规则，说法听风格原文。

不管哪个媒体：不用长破折号；数字有来源，不确定的标「待确认」；不编经历、引语、数据。

## Profile 感知：风格放在画像里

| 目录 | 内容 |
|---|---|
| `profiles/<画像>/voice/` | 中文风格 |
| `profiles/<画像>/voice-en/` | 英文风格。英文稿必须对照它写，不拿中文稿翻译 |

每个目录里有：`corpus.md` 风格原文，`profile.json` 统计，`sentences.md` 句子库，`edits.md` 用户改稿的前后对照，`outlines.md`（可选）长文怎么展开。

- **不能放在画像文件夹第一层。** 那里的 `.md` 每轮对话都会整份发给模型，脚本会拒绝。
- 没指定画像，先问用哪个。画像没有对应语言的风格目录，先按下一节建；用户不想建，改用 `social-content`，并说明写出来不会像本人。
- 风格原文、画像都是私人内容，不进 Git，不在回复里整段贴出来。

## 第一次用：建风格

1. 问用户要风格文档的路径，支持 .md、.txt、.docx。提醒先删掉 AI 写过或润色过的、不能代表这种风格的段落。
2. 在项目根运行：

   ```bash
   python skills/builtin/x-style-rewrite/scripts/style.py build <文档...> --dir profiles/<画像>/voice
   ```

3. 通读 `corpus.md`，挑原句写进 `sentences.md`，一个字都不改。每类一个 `## 开头` 这样的标题，每句一行 `- 原句`。分类：开头、转折、举例、讲数据、下判断、吐槽、收尾。每类 10 到 30 句，原文没有的类别就空着。
4. 核对，对不上的换成真正的原句，直到通过：

   ```bash
   python skills/builtin/x-style-rewrite/scripts/style.py bank --dir profiles/<画像>/voice
   ```

## 每篇的流程

工作文件放 `outputs/<主题>/assets/`，成稿放 `outputs/<主题>/`。

### 1. 提取事实

把原文案存成 `source.txt`，再写 `facts.md`：核心观点、事实和数据（带来源）、案例、因果关系、**用户的判断**。判断来自用户选题时定的角度，没说就问一句，不替用户编。

用最短的词组写，不保留原文案的句子、比喻和段落顺序。真实引语可以原样保留，注明是谁说的。

### 2. 重新写

动笔前重读 `corpus.md`、`sentences.md`，有 `edits.md` 也读。**这一步不看 `source.txt`，只看 `facts.md`。**

1. 读目标媒体的规则文件，定结构：分几条，每条讲哪一个点，钩子用哪个事实，结尾怎么收。
2. 从风格原文里找 3 段情境最接近的，学它们的用词、语气和接话方式，照着写，存成 `draft.txt`。串帖用单独一行的 `---` 分条。
3. 每写一句，都要能在风格原文里找到句式、长短、语气相近的句子。
4. 学写法，不搬内容：风格原文里的经历、案例、数据属于那篇文章，不能写进新稿。
5. 事实清单里没有的事实不写。

超过 1000 字的稿子分段写：先列出每段讲什么给用户确认，再一段存一个文件，每段单独走完第 3、4 步，合成后再对全稿检查一次。

### 3. 检查

先跑硬规则（`--chars` 按媒体规则填，X 不用填）：

```bash
python skills/builtin/x-style-rewrite/scripts/style.py check --dir profiles/<画像>/voice \
  --draft outputs/<主题>/assets/draft.txt --source outputs/<主题>/assets/source.txt
```

「不过」的必须改。专有名词和引语造成的重复可以保留，要告诉用户。「留意」的自己判断。

再逐句检查。能开子 Agent 就交给它，只给 `corpus.md` 和 `draft.txt`，不给写稿过程；不能开就重读风格原文再查。每一句写一条，存成 `judge.json`：

```json
[{"sentence": "稿子里的句子", "ref": "风格原文里最接近的原句", "pass": true, "why": ""}]
```

标准：这句混进风格原文里，熟悉作者的读者能不能看出来。看得出来就是 `false`，`why` 写清哪里不像；拿不准也判 `false`。不因为帖子结构和风格原文不同就判不合格。然后核对检查表：

```bash
python skills/builtin/x-style-rewrite/scripts/style.py verify --dir profiles/<画像>/voice \
  --draft outputs/<主题>/assets/draft.txt --judge outputs/<主题>/assets/judge.json
```

### 4. 只重写不合格的句子

带着前后各一句、参考原句和 `why` 重写，合格的句子不动，再回到第 3 步。最多 3 轮，仍不合格的标给用户改。最后通读一遍，再按媒体规则过一遍结构。

### 5. 交稿

给用户三样：正文；没通过的句子和原因；标了「待确认」的数字。用户认可后，按媒体规则里的「交稿以后」做。

**成稿不再交给 text-polisher、style-transfer、social-content 或 skill-global-deai 改写**，也不补 `[📝]`、`[💬]` 这类标记。发布前的检查照跑，没通过就回到第 4 步，只改那一句。

## 用户改了稿子

把改前改后各存一个文件，记下来，下次写稿会读到：

```bash
python skills/builtin/x-style-rewrite/scripts/style.py learn --dir profiles/<画像>/voice --before <改前> --after <改后>
```

## 不做

- 不发帖，不替用户定选题
- 不照抄风格原文，也不照抄原文案
- 风格原文是别人写的，只学写法，不冒充那个人，不署 TA 的名字，不借用 TA 的经历
