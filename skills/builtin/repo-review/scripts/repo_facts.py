# -*- coding: utf-8 -*-
"""GitHub 项目试用栏目的取数和打分。只用标准库，只读公开数据，不下载、不运行项目代码。

  repo_facts.py trending [--since weekly] [--lang python]   GitHub 官方热榜
  repo_facts.py facts <owner/repo>                          一个项目的客观数据
  repo_facts.py score --demand 1 --license 1 --cost 0.5 --moat 0 --maturity 0.5 [--risk]

环境变量 GITHUB_TOKEN 可选，不设每小时 60 次。退出码：0 成功，1 出错。
"""
import argparse, base64, datetime, html, json, os, re, sys, urllib.error, urllib.parse, urllib.request

UA = "repo-review/1.0"
LICENSES = {
    "MIT": "可商用，保留版权声明", "BSD-2-Clause": "可商用，保留版权声明", "BSD-3-Clause": "可商用，保留版权声明",
    "ISC": "可商用，保留版权声明", "Unlicense": "可商用", "CC0-1.0": "可商用",
    "Apache-2.0": "可商用，保留声明并注明改动，不含商标授权",
    "MPL-2.0": "可商用，改过的原文件要公开", "LGPL-3.0": "可商用，改了这个库本身要公开",
    "GPL-3.0": "可商用，把软件分发给别人时要公开源码", "GPL-2.0": "可商用，把软件分发给别人时要公开源码",
    "AGPL-3.0": "可商用，改过再做成网站，要向用户公开源码",
}
FILES = ["Dockerfile", "docker-compose.yml", "docker-compose.yaml", "compose.yaml", "compose.yml", "vercel.json",
         "wrangler.toml", "wrangler.jsonc", "package.json", "pyproject.toml", "requirements.txt", "Cargo.toml", "go.mod"]
HINTS = {
    "要 NVIDIA 显卡": r"\bcuda\b|\bnvidia\b|\bvram\b", "支持 Mac": r"apple silicon|\bmps\b|\bmlx\b|\bmacos\b",
    "要模型 API key": r"api[_ -]?key", "有模型权重": r"huggingface\.co|modelscope\.cn", "提到 Docker": r"\bdocker\b",
}


def die(msg):
    print("错误：" + msg)
    sys.exit(1)


def fetch(url, api=False):
    headers = {"User-Agent": UA}
    if api:
        headers["Accept"] = "application/vnd.github+json"
        if os.environ.get("GITHUB_TOKEN"):
            headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=20) as r:
            return r.read().decode("utf-8", "replace"), r.headers
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None, e.headers
        if e.code in (403, 429):
            die("GitHub 限制了访问次数，过一小时再试，或设置 GITHUB_TOKEN")
        die("GitHub 返回 %d：%s" % (e.code, url))
    except (urllib.error.URLError, OSError) as e:
        die("连不上 GitHub：%s" % e)


def parse_trending(page):
    clean = lambda s: html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s))).strip()
    out = []
    for art in re.findall(r"<article\b.*?</article>", page, re.S):
        head = re.search(r"<h2.*?</h2>", art, re.S)
        name = head and re.search(r'href="/([\w.-]+/[\w.-]+)"', head.group(0))
        if not name:
            continue
        desc = re.search(r'<p class="[^"]*col-9[^"]*">(.*?)</p>', art, re.S)
        lang = re.search(r'itemprop="programmingLanguage">([^<]+)', art)
        total = re.search(r'href="/[^"]+/stargazers"[^>]*>(.*?)</a>', art, re.S)
        gain = re.search(r"([\d,]+) stars? (?:today|this week|this month)", clean(art))
        out.append({"项目": name.group(1), "新增star": gain.group(1) if gain else "",
                    "总star": clean(total.group(1)) if total else "", "语言": lang.group(1).strip() if lang else "",
                    "简介": clean(desc.group(1)) if desc else ""})
    return out


def cmd_trending(a):
    url = "https://github.com/trending" + ("/" + urllib.parse.quote(a.lang) if a.lang else "") + "?since=" + a.since
    page, _ = fetch(url)
    rows = parse_trending(page or "")
    if not rows:
        die("热榜页面读不出项目，可能改版了，直接打开 " + url)
    print(json.dumps(rows, ensure_ascii=False, indent=2))


def count(url):
    """用分页信息数总数，只请求一次。"""
    body, headers = fetch(url + ("&" if "?" in url else "?") + "per_page=1", api=True)
    m = re.search(r'[?&]page=(\d+)>; rel="last"', headers.get("Link") or "")
    return int(m.group(1)) if m else len(json.loads(body or "[]"))


def cmd_facts(a):
    m = re.match(r"^(?:https://github\.com/)?([\w.-]+/[\w.-]+?)(?:\.git)?/?$", a.repo)
    if not m:
        die("项目要写成 owner/repo")
    base = "https://api.github.com/repos/" + m.group(1)
    body, _ = fetch(base, api=True)
    if body is None:
        die("没有这个项目：" + m.group(1))
    r = json.loads(body)
    since = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=90)).strftime("%Y-%m-%dT%H:%M:%SZ")
    rel, _ = fetch(base + "/releases/latest", api=True)
    rel = json.loads(rel) if rel else {}
    readme, _ = fetch(base + "/readme", api=True)
    readme = base64.b64decode(json.loads(readme)["content"]).decode("utf-8", "replace") if readme else ""
    root, _ = fetch(base + "/contents/", api=True)
    root = {f["name"] for f in json.loads(root or "[]")}
    spdx = (r.get("license") or {}).get("spdx_id")
    if not spdx:
        lic = "没有识别到协议文件。默认不能商用，要联系作者"
    else:
        lic = LICENSES.get(spdx, "自定义或少见的协议，必须读原文")
    print(json.dumps({
        "项目": r["full_name"], "简介": r.get("description"), "官网": r.get("homepage"), "语言": r.get("language"),
        "star": r["stargazers_count"], "fork": r["forks_count"], "未关闭issue和PR": r["open_issues_count"],
        "贡献者": count(base + "/contributors"), "近90天提交": count(base + "/commits?since=" + since),
        "创建": r["created_at"][:10], "最近提交": r["pushed_at"][:10], "已归档": r["archived"],
        "最新版本": rel.get("tag_name"), "版本日期": (rel.get("published_at") or "")[:10],
        "协议": spdx, "协议说明": lic,
        "根目录文件": [f for f in FILES if f in root] + sorted(f for f in root if re.match(r"(?i)licen[cs]e|copying", f)),
        "README线索": [k for k, p in HINTS.items() if re.search(p, readme, re.I)],
        "取数时间": datetime.date.today().isoformat(),
    }, ensure_ascii=False, indent=2))
    print("提醒：协议只看了代码。模型权重、数据集、素材可能另有协议，要分别查")


def stars(demand, license_, cost, moat, maturity, risk=False):
    total, why = demand + license_ + cost + moat + maturity, ""
    if license_ == 0 and total > 1:
        total, why = 1, "协议不允许商用，最高 1 星"
    elif risk and total > 2:
        total, why = 2, "有严重安全或合规问题，最高 2 星"
    return total, why


def cmd_score(a):
    total, why = stars(a.demand, a.license, a.cost, a.moat, a.maturity, a.risk)
    print("商用前景：%g / 5 %s" % (total, "★" * int(total) + ("½" if total % 1 else "")))
    if why:
        print("封顶原因：" + why)


def main():
    p = argparse.ArgumentParser(description="GitHub 项目试用栏目的取数和打分")
    sub = p.add_subparsers(dest="cmd")
    sub.required = True
    t = sub.add_parser("trending")
    t.add_argument("--since", choices=["daily", "weekly", "monthly"], default="weekly")
    t.add_argument("--lang")
    t.set_defaults(fn=cmd_trending)
    f = sub.add_parser("facts")
    f.add_argument("repo")
    f.set_defaults(fn=cmd_facts)
    s = sub.add_parser("score")
    s.add_argument("--demand", type=float, choices=[0, 0.5, 1], required=True)
    s.add_argument("--license", type=float, choices=[0, 0.5, 1], required=True)
    s.add_argument("--cost", type=float, choices=[0, 0.5, 1], required=True)
    s.add_argument("--moat", type=float, choices=[0, 0.5, 1], required=True)
    s.add_argument("--maturity", type=float, choices=[0, 0.5, 1], required=True)
    s.add_argument("--risk", action="store_true", help="有严重安全或合规问题")
    s.set_defaults(fn=cmd_score)
    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
