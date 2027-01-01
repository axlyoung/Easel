# -*- coding: utf-8 -*-
"""x-style-rewrite / x-topic-hunter / repo-review 的离线测试，不访问网络。"""
import io
import json
import subprocess
import sys
import urllib.error
from importlib import util
from pathlib import Path

import pytest

from easel import persona

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills" / "builtin"
STYLE = SKILLS / "x-style-rewrite" / "scripts" / "style.py"
CORPUS = "这事我干过。头一回弄的时候，啥也不懂，硬着头皮上。\n你猜怎么着？三天就跑通了。\n后来我才明白，慢就是快。\n" * 40


def load(path):
    spec = util.spec_from_file_location(path.stem + "_t", path)
    mod = util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def style(*args):
    return subprocess.run([sys.executable, str(STYLE), *map(str, args)], capture_output=True, text=True, encoding="utf-8")


@pytest.fixture()
def voice(tmp_path):
    src = tmp_path / "mine.txt"
    src.write_text(CORPUS, encoding="utf-8")
    d = tmp_path / "profiles" / "me" / "voice"
    r = style("build", src, "--dir", d)
    assert r.returncode == 0, r.stdout + r.stderr
    return d


def test_style_refuses_profile_top_level(tmp_path):
    src = tmp_path / "mine.txt"
    src.write_text(CORPUS, encoding="utf-8")
    top = tmp_path / "profiles" / "me"
    r = style("build", src, "--dir", top)
    assert r.returncode == 1 and "voice" in r.stdout
    assert not (top / "corpus.md").exists()


def test_style_dir_is_required(tmp_path):
    assert style("bank").returncode == 2


def test_voice_is_not_sent_with_every_chat_turn(voice, monkeypatch):
    (voice.parent / "style.md").write_text("语气直接", encoding="utf-8")
    monkeypatch.setattr(persona, "PROFILES_DIR", voice.parents[1])
    assert persona.load_profile_text("me") == "语气直接"


def test_voice_is_git_ignored():
    for name in ("voice", "voice-en"):
        r = subprocess.run(["git", "check-ignore", "-q", f"profiles/me/{name}/corpus.md"], cwd=ROOT)
        assert r.returncode == 0


def test_style_flow(voice, tmp_path):
    bank = voice / "sentences.md"
    bank.write_text("## 开头\n- 这事我干过。\n", encoding="utf-8")
    assert style("bank", "--dir", voice).returncode == 0
    bank.write_text("## 开头\n- 这句是编的，原文没有。\n", encoding="utf-8")
    assert style("bank", "--dir", voice).returncode == 2

    draft, judge = tmp_path / "draft.txt", tmp_path / "judge.json"
    draft.write_text("值得注意的是，这个工具赋能了开发者。", encoding="utf-8")
    assert style("check", "--dir", voice, "--draft", draft).returncode == 2
    draft.write_text("这工具我装了。头一回跑，报错三次。", encoding="utf-8")
    assert style("check", "--dir", voice, "--draft", draft).returncode == 0
    rows = [{"sentence": "这工具我装了。", "ref": "这事我干过。", "pass": True, "why": ""},
            {"sentence": "头一回跑，报错三次。", "ref": "头一回弄的时候，啥也不懂，硬着头皮上。", "pass": True, "why": ""}]
    judge.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    assert style("verify", "--dir", voice, "--draft", draft, "--judge", judge).returncode == 0
    judge.write_text(json.dumps(rows[:1], ensure_ascii=False), encoding="utf-8")
    assert style("verify", "--dir", voice, "--draft", draft, "--judge", judge).returncode == 2


def test_english_draft_needs_english_voice(voice, tmp_path):
    draft = tmp_path / "draft.txt"
    draft.write_text("I ran it on a Mac Mini. It broke twice.", encoding="utf-8")
    assert style("check", "--dir", voice, "--draft", draft).returncode == 1


def test_final_wording_rule_reaches_every_agent():
    text = (ROOT / "agents" / "workspace" / "AGENTS.md").read_text(encoding="utf-8")
    assert "x-style-rewrite" in text and "不能再润色" in text
    for name in ("skill-x-publisher", "skill-global-deai", "skill-global-creator"):
        assert "x-style-rewrite" in (SKILLS / name / "SKILL.md").read_text(encoding="utf-8"), name


def test_topic_feed_filters_banned_and_already_posted(tmp_path):
    feed = load(SKILLS / "x-topic-hunter" / "scripts" / "x_feed.py")
    log = tmp_path / "publish-log.json"
    log.write_text(json.dumps({"entries": [{"title": "Claude 又更新了", "notes": "Claude 又更新了，这次能自己跑测试"}]},
                              ensure_ascii=False), encoding="utf-8")
    rows = [{"title": t} for t in ("Claude 又更新了，这次能自己跑测试", "美国大选最新民调", "一个人做了个记账应用")]
    kept, dropped, total = feed.pick({"groups": {"AI": rows}}, hours=0, posted=feed.load_posted(str(log)))
    assert [r["title"] for r in kept] == ["一个人做了个记账应用"]
    assert total == 1 and len(dropped) == 2


def test_rank_stops_when_site_refuses(monkeypatch, capsys):
    rank = load(SKILLS / "x-topic-hunter" / "scripts" / "x_rank.py")

    def refuse(*_a, **_k):
        raise urllib.error.HTTPError("https://xbangdan.com/words/", 403, "Forbidden", {}, io.BytesIO())

    monkeypatch.setattr(rank.urllib.request, "urlopen", refuse)
    with pytest.raises(SystemExit) as e:
        rank.fetch("/words/")
    assert e.value.code == 2 and "不要绕过" in capsys.readouterr().out


@pytest.mark.parametrize("scores,risk,cap", [
    ((1, 0, 1, 1, 1), False, 1), ((1, 1, 1, 1, 1), True, 2), ((1, 1, 1, 1, 1), False, 5)])
def test_commercial_score_is_capped(scores, risk, cap):
    args = [sys.executable, str(SKILLS / "repo-review" / "scripts" / "repo_facts.py"), "score"]
    for key, value in zip(("demand", "license", "cost", "moat", "maturity"), scores):
        args += ["--" + key, str(value)]
    r = subprocess.run(args + (["--risk"] if risk else []), capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stdout + r.stderr
    assert f"{cap} / 5 ★" in r.stdout, r.stdout
