# -*- coding: utf-8 -*-
"""风格改写的本地工具。只用标准库，不联网。

  style.py build  <风格文档...>                 整理风格原文，统计句长、标点、常用开头和结尾
  style.py bank                                 核对句子库里的每一句都真的出自风格原文
  style.py check  --draft 稿.txt [--source 原文案.txt] [--chars 200-400]   硬规则检查
  style.py verify --draft 稿.txt --judge judge.json      核对逐句检查表
  style.py learn  --before 改前.txt --after 改后.txt     记下用户的手动修改

每条命令都要 --dir profiles/<画像>/voice（英文用 voice-en）。一个目录一种风格，一种语言。
中文按字算，英文按词算，自动识别。
退出码：0 通过，1 用法或文件错误，2 检查不通过。
"""
import argparse, collections, datetime, io, json, os, re, sys, zipfile
from xml.etree import ElementTree

COPY_MAX = 12          # 连续这么多字与别处相同，算照抄
COPY_MAX_WORDS = 8     # 英文按词
MIN_CORPUS = 3000      # 风格原文少于这个字数，统计只作参考
BIG_CORPUS = 40000     # 超过这个字数，提醒挑选，不必全放进提示词
MIN_WORDS, BIG_WORDS = 2000, 25000     # 英文的同样两条线
AI_PHRASES = [
    "值得注意的是", "值得一提的是", "需要注意的是", "总而言之", "综上所述", "总的来说", "总之", "让我们",
    "不仅如此", "与此同时", "在这个", "随着", "众所周知", "毋庸置疑", "不可否认", "换句话说", "由此可见",
    "本质上", "归根结底", "赋能", "深度解析", "一文读懂", "底层逻辑", "至关重要", "不可或缺", "彰显",
    "助力", "引领", "重塑", "颠覆", "要点如下", "总结一下", "首先", "其次", "真正的",
]
AI_PATTERNS = [
    (r"不仅[^。！？\n]{1,30}(?:而且|更|还)", "不仅……更/而且/还"),
    (r"不是[^。！？\n]{1,30}[，,]?而是", "不是……而是"),
    (r"无论是[^。！？\n]{1,30}还是", "无论是……还是"),
    (r"(?:这|它)意味着", "这意味着"),
]
AI_PHRASES_EN = [
    "delve", "in today's world", "in today's fast-paced", "ever-evolving", "game-changer", "game changer",
    "it's worth noting", "it's important to note", "let's dive in", "dive deep", "deep dive", "buckle up",
    "without further ado", "in conclusion", "at the end of the day", "tapestry", "testament to", "seamless",
    "leverage", "unlock the", "unleash", "revolutionize", "cutting-edge", "groundbreaking", "navigate the",
    "landscape of", "moreover", "furthermore", "additionally", "here's the thing", "here's the kicker",
    "but here's where it gets interesting", "let that sink in", "the truth is", "imagine a world",
    "welcome back to the channel", "smash that like", "thanks for watching",
]
AI_PATTERNS_EN = [
    (r"\b(?:isn't|is not|it's not|wasn't|aren't|not) (?:just|only|merely|simply)\b[^.!?\n]{1,80}", "not just X, (it's) Y"),
    (r"\b(?:it's|this is|that's) not (?:about )?[^.!?,\n]{1,50}[,.;] (?:it's|this is|that's)\b", "it's not X, it's Y"),
    (r"\bwhether you're\b[^.!?\n]{1,60}\bor\b", "whether you're X or Y"),
]
ABBR = r"(?:\b(?:Mr|Mrs|Ms|Dr|Prof|St|vs|etc|Inc|Ltd|Corp|No|Jr|Sr)|\b[A-Z](?:\.[A-Z])*|\be\.g|\bi\.e)\.$"
PUNCT = "！!；;：:“”\"「」『』（）()…～~、？?"


def die(msg):
    print("错误：" + msg)
    sys.exit(1)


def read(path):
    path = os.path.expanduser(path)
    if not os.path.isfile(path):
        die("找不到文件 " + path)
    if path.lower().endswith(".docx"):
        return read_docx(path)
    if not path.lower().endswith((".md", ".txt", ".json")):
        die("只支持 .md .txt .docx，先把它另存：" + path)
    raw = io.open(path, "rb").read()
    for enc in ("utf-8-sig", "gb18030"):
        try:
            return raw.decode(enc).replace("\r\n", "\n").replace("\r", "\n")
        except UnicodeDecodeError:
            pass
    die("认不出编码，另存为 UTF-8：" + path)


def read_docx(path):
    w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    with zipfile.ZipFile(path) as z:
        root = ElementTree.fromstring(z.read("word/document.xml"))
    return "\n".join("".join(t.text or "" for t in p.iter(w + "t")) for p in root.iter(w + "p"))


def write(path, text):
    with io.open(path, "w", encoding="utf-8") as f:
        f.write(text)


def strip_markdown(text):
    text = re.sub(r"^\s{0,3}(?:#{1,6}\s+|>\s?|[-*+]\s+)", "", text, flags=re.M)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    return re.sub(r"\*\*|__|`", "", text)


def norm(text):
    """去掉标点、空白和大小写差别，只比字。"""
    return re.sub(r"[\W_]+", "", text.lower())


def is_en(text):
    han = len(re.findall(r"[\u4e00-\u9fff]", text))
    return len(re.findall(r"[A-Za-z]+", text)) > han


def plain_quotes(text):
    return text.translate({0x2018: "'", 0x2019: "'", 0x201c: '"', 0x201d: '"'})


def words(text):
    return re.findall(r"[a-z0-9]+(?:['.][a-z0-9]+)*", plain_quotes(text).lower())


def size(text):
    """中文数字数，英文数词数，标点不算。"""
    return len(words(text)) if is_en(text) else len(norm(text))


def sentences_en(text):
    out = []
    for line in text.split("\n"):
        cur = ""
        for part in re.split(r"(?<=[.!?…])([\"'”’)]*\s+)", line):
            cur += part
            if part.strip() and re.search(r"[.!?…]$", part) and not re.search(ABBR, part):
                out.append(cur)
                cur = ""
        out.append(cur)
    return [p.strip() for p in out if norm(p) and p.strip() != "---"]


def sentences(text):
    if is_en(text):
        return sentences_en(text)
    parts = re.findall(r"[^。！？!?…\n]+[。！？!?…]*[”」』）)]*", text)
    return [p.strip() for p in parts if norm(p) and p.strip() != "---"]


def paragraphs(text):
    return [p.strip() for p in re.split(r"\n+", text) if norm(p)]


def pct(values, p):
    values = sorted(values)
    return values[min(len(values) - 1, int(round(p * (len(values) - 1))))] if values else 0


def ai_hits(text):
    if is_en(text):
        low = plain_quotes(text).lower()
        hits = collections.Counter()
        for phrase in AI_PHRASES_EN:
            n = len(re.findall(r"\b" + re.escape(phrase), low))
            if n:
                hits[phrase] = n
        for pattern, name in AI_PATTERNS_EN:
            n = len(re.findall(pattern, low))
            if n:
                hits[name] = n
        return hits
    hits = collections.Counter({p: text.count(p) for p in AI_PHRASES if p in text})
    for pattern, name in AI_PATTERNS:
        n = len(re.findall(pattern, text))
        if n:
            hits[name] = n
    return hits


def copied(text, other):
    """text 里和 other 连续 COPY_MAX 个字以上相同的片段。产品名、数字这类不算。"""
    if is_en(text):
        return copied_en(text, other) if is_en(other) else []
    a, b, out, i = norm(text), norm(other), [], 0
    while i + COPY_MAX <= len(a):
        if a[i:i + COPY_MAX] not in b:
            i += 1
            continue
        j = i + COPY_MAX
        while j < len(a) and a[i:j + 1] in b:
            j += 1
        if len(re.findall(r"[\u4e00-\u9fff]", a[i:j])) >= 8:
            out.append(a[i:j])
        i = j
    return out


def copied_en(text, other):
    a, b, out, i = words(text), " " + " ".join(words(other)) + " ", [], 0
    while i + COPY_MAX_WORDS <= len(a):
        j = i + COPY_MAX_WORDS
        if " " + " ".join(a[i:j]) + " " not in b:
            i += 1
            continue
        while j < len(a) and " " + " ".join(a[i:j + 1]) + " " in b:
            j += 1
        out.append(" ".join(a[i:j]))
        i = j
    return out


def check_dir(d):
    """画像第一层的 .md 会被 easel/persona.py 拼进每轮对话，风格原文不能放在那里。"""
    path = os.path.abspath(os.path.expanduser(d))
    if os.path.basename(path) == "profiles" or os.path.basename(os.path.dirname(path)) == "profiles":
        die("风格要放在画像的子文件夹里，比如 profiles/<画像>/voice，不能放在画像第一层")
    return path


def load_style(d):
    if not os.path.isfile(os.path.join(d, "corpus.md")):
        die("还没有风格原文，先跑 build")
    return read(os.path.join(d, "corpus.md")), json.loads(read(os.path.join(d, "profile.json")))


def cmd_build(a):
    corpus = "\n\n".join(strip_markdown(read(f)).strip() for f in a.files)
    sents, paras = sentences(corpus), paragraphs(corpus)
    if not sents:
        die("文档里没有读到文字")
    en = is_en(corpus)
    unit, low, big = ("词", MIN_WORDS, BIG_WORDS) if en else ("字", MIN_CORPUS, BIG_CORPUS)
    if en:
        corpus = plain_quotes(corpus)
    head = (lambda s: " ".join(words(s)[:2])) if en else (lambda s: norm(s)[:2])
    tail = (lambda s: " ".join(words(s)[-2:])) if en else (lambda s: norm(s)[-2:])
    lens = [size(s) for s in sents]
    n = size(corpus)
    profile = {
        "语言": "英文" if en else "中文", "字数": n, "句数": len(sents),
        "句长": {"短": pct(lens, .1), "中位": pct(lens, .5), "长": pct(lens, .9), "上限": pct(lens, .98)},
        "段落字数中位": pct([size(p) for p in paras], .5),
        "问句占比": round(sum(s.rstrip("”」』）)").endswith(("？", "?")) for s in sents) / float(len(sents)), 3),
        "每千字标点": {c: round(corpus.count(c) * 1000.0 / n, 2) for c in PUNCT if c in corpus},
        "常用开头": [w for w, c in collections.Counter(head(s) for s in sents).most_common(20) if c > 1],
        "常用结尾": [w for w, c in collections.Counter(tail(s) for s in sents).most_common(20) if c > 1],
        "原文自己就用的套话": dict(ai_hits(corpus)),
    }
    os.makedirs(a.dir, exist_ok=True)
    write(os.path.join(a.dir, "corpus.md"), corpus + "\n")
    write(os.path.join(a.dir, "profile.json"), json.dumps(profile, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(profile, ensure_ascii=False, indent=2))
    if n < low:
        print("提醒：只有 %d %s，偏少，统计只作参考" % (n, unit))
    if n > big:
        print("提醒：有 %d %s，挑最能代表这种风格的 1 到 %s就够" % (n, unit, "2 万词" if en else "3 万字"))
    if en and n / float(len(sents)) > 40:
        print("提醒：平均每句超过 40 词，多半是字幕没有标点，先补标点再 build，用词一个都不改")
    print("已写到 " + a.dir)
    return 0


def cmd_bank(a):
    corpus, _ = load_style(a.dir)
    lines = re.findall(r"^\s*-\s+(.+)$", read(os.path.join(a.dir, "sentences.md")), re.M)
    whole = norm(corpus)
    bad = [l for l in lines if norm(l) not in whole]
    for l in bad:
        print("不过：风格原文里没有这句：" + l)
    print("句子库 %d 句，%d 句对不上" % (len(lines), len(bad)))
    return 2 if bad or not lines else 0


def cmd_check(a):
    corpus, prof = load_style(a.dir)
    draft = read(a.draft)
    en = is_en(draft)
    if en != is_en(corpus):
        die("稿子是%s，风格原文是%s，用 --dir 换成同一种语言的风格目录" % (("英文", "中文") if en else ("中文", "英文")))
    if en:
        draft = plain_quotes(draft)
    unit = "词" if en else "字"
    errors, notes = [], []
    own = prof["原文自己就用的套话"]
    for name, n in ai_hits(draft).items():
        if name not in own:
            errors.append("套话，风格原文从没用过：%s（%d 处）" % (name, n))
    if re.search("[—–]", draft):
        errors.append("有长破折号")
    if re.search(r"\*\*|^#{1,6}\s", draft, re.M):
        errors.append("有 Markdown 记号，发出去会原样显示")
    unused = [c for c in PUNCT if c in draft and c not in corpus]
    if unused:
        (errors if prof["字数"] >= (MIN_WORDS if en else MIN_CORPUS) else notes).append("风格原文从没用过的标点：" + " ".join(unused))
    for frag in copied(draft, corpus):
        errors.append("照抄了风格原文：" + frag)
    for path in a.source or []:
        for frag in copied(draft, read(path)):
            errors.append("和原文案连续相同：%s（专有名词或引语可以保留）" % frag)
    if a.chars:
        m = re.match(r"^(\d+)-(\d+)$", a.chars)
        if not m:
            die("--chars 要写成 200-400 这种")
        n = size(draft) if en else len(re.sub(r"\s", "", draft))
        if not int(m.group(1)) <= n <= int(m.group(2)):
            notes.append("正文 %d %s，这个媒体优先 %s %s" % (n, "词" if en else "字（含标点）", a.chars, unit))
    limit = prof["句长"]["上限"]
    for s in sentences(draft):
        if size(s) > limit:
            notes.append("这句 %d %s，风格原文 98%% 的句子不超过 %d %s：%s" % (size(s), unit, limit, unit, s))
    for e in errors:
        print("不过：" + e)
    for n in notes:
        print("留意：" + n)
    print("硬规则：%s（%d 项不过，%d 项留意）" % ("不过" if errors else "过", len(errors), len(notes)))
    return 2 if errors else 0


def cmd_verify(a):
    corpus, _ = load_style(a.dir)
    whole, errors, failed = norm(corpus), [], []
    try:
        rows = json.loads(read(a.judge))
        table = {norm(r["sentence"]): r for r in rows}
    except (ValueError, KeyError, TypeError) as e:
        die("judge.json 格式不对：%r" % e)
    todo = sentences(read(a.draft))
    for s in todo:
        r = table.get(norm(s))
        if r is None:
            errors.append("漏查了：" + s)
        elif not norm(r.get("ref") or "") and r.get("pass") is True:
            errors.append("判了通过却没给参考原句：" + s)
        elif norm(r.get("ref") or "") not in whole:
            errors.append("参考原句是编的，风格原文里没有：" + r["ref"])
        elif r.get("pass") is not True:
            failed.append((s, r.get("why", "")))
    for e in errors:
        print("检查表有问题：" + e)
    for s, why in failed:
        print("要重写：%s ｜ %s" % (s, why))
    print("共 %d 句，要重写 %d 句，检查表问题 %d 处" % (len(todo), len(failed), len(errors)))
    return 2 if errors or failed or not todo else 0


def cmd_learn(a):
    load_style(a.dir)
    before, after = read(a.before).strip(), read(a.after).strip()
    if before == after:
        die("改前和改后一样，没有可记的")
    with io.open(os.path.join(a.dir, "edits.md"), "a", encoding="utf-8") as f:
        f.write("## %s\n\n改前：\n%s\n\n改后：\n%s\n\n" % (datetime.date.today().isoformat(), before, after))
    print("已记到 " + os.path.join(a.dir, "edits.md"))
    return 0


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="风格改写的本地工具")
    sub = p.add_subparsers(dest="cmd")
    sub.required = True
    c = {}
    for name, fn in (("build", cmd_build), ("bank", cmd_bank), ("check", cmd_check), ("verify", cmd_verify), ("learn", cmd_learn)):
        c[name] = sub.add_parser(name)
        c[name].set_defaults(fn=fn)
        c[name].add_argument("--dir", required=True, help="风格目录，如 profiles/<画像>/voice")
    c["build"].add_argument("files", nargs="+")
    c["check"].add_argument("--draft", required=True)
    c["check"].add_argument("--source", action="append")
    c["check"].add_argument("--chars")
    c["verify"].add_argument("--draft", required=True)
    c["verify"].add_argument("--judge", required=True)
    c["learn"].add_argument("--before", required=True)
    c["learn"].add_argument("--after", required=True)
    a = p.parse_args()
    a.dir = check_dir(a.dir)
    sys.exit(a.fn(a))


if __name__ == "__main__":
    main()
