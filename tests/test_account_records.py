"""发布记录、内容日历、发帖频率、数据快照与复盘都按账号分开。"""
from __future__ import annotations

import argparse
import importlib.util
import json
import shutil
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

import account_registry as registry

ROOT = Path(__file__).resolve().parents[1]
SHARED = ROOT / "skills/shared/scripts"
BUILTIN = ROOT / "skills/builtin"


def load(path: Path):
    spec = importlib.util.spec_from_file_location(f"records_{path.stem}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def second_xhs():
    return registry.add("xiaohongshu", "小号", ["职场"])["id"]


def run_json(module, argv, capsys):
    module.main([str(item) for item in argv])
    return json.loads(capsys.readouterr().out)


# ── 登记簿 ────────────────────────────────────────────────────────────
@pytest.mark.parametrize("name, code", [
    ("小红书", "xiaohongshu"), ("xhs", "xiaohongshu"), ("x", "twitter-x"), ("推特 X", "twitter-x"),
    ("公众号", "wechat-oa"), ("视频号", "weixin-channels"), ("LinkedIn", ""), ("", ""),
])
def test_platform_names_resolve_to_registry_code(name, code):
    assert registry.platform_code(name) == code


def test_old_records_belong_to_the_default_account(second_xhs):
    assert registry.account_of({"platform": "小红书"}) == "xiaohongshu"
    assert registry.account_title({"platform": "小红书"}) == "小红书"
    assert registry.account_title({"platform": "小红书", "account": second_xhs}) == "小红书「小号」"
    registry.remove(second_xhs)
    assert registry.account_title({"platform": "小红书", "account": second_xhs}) == "小红书「已删除的账号」"


def test_registry_is_found_from_the_flattened_agent_workspace(tmp_path, monkeypatch):
    monkeypatch.delenv("EASEL_ROOT", raising=False)
    scripts = tmp_path / "ws/shared/scripts"
    scripts.mkdir(parents=True)
    (tmp_path / "ws/outputs").mkdir()
    shutil.copy(SHARED / "account_registry.py", scripts)
    assert load(scripts / "account_registry.py").REGISTRY_FILE.parent == (tmp_path / "ws/outputs").resolve()


# ── 发布记录 ──────────────────────────────────────────────────────────
def test_publish_log_records_and_filters_by_account(tmp_path, capsys, monkeypatch, second_xhs):
    log = load(BUILTIN / "skill-publish-log/scripts/log.py")
    data = tmp_path / "publish-log.json"
    data.write_text(json.dumps({"entries": [{"id": 1, "platform": "小红书", "title": "旧"}]}), encoding="utf-8")

    with pytest.raises(SystemExit, match="有 2 个账号"):
        log.main(["--data", str(data), "record", "--platform", "小红书", "--title", "没说哪个号"])
    monkeypatch.setenv(registry.ENV_ACCOUNT, second_xhs)
    assert run_json(log, ["--data", data, "record", "--platform", "小红书", "--title", "新"],
                    capsys)["entry"]["account"] == second_xhs
    monkeypatch.delenv(registry.ENV_ACCOUNT)

    def titles(*extra):
        return [e["title"] for e in run_json(log, ["--data", data, "query", *extra], capsys)["entries"]]

    assert titles("--account", second_xhs) == ["新"]
    assert titles("--account", "xiaohongshu") == ["旧"]
    assert sorted(titles()) == ["新", "旧"]


def test_single_account_and_unregistered_platforms_need_no_choice(tmp_path, capsys):
    log = load(BUILTIN / "skill-publish-log/scripts/log.py")
    data = tmp_path / "log.json"
    for platform, account in (("小红书", "xiaohongshu"), ("微博", "")):
        assert run_json(log, ["--data", data, "record", "--platform", platform, "--title", "t"],
                        capsys)["entry"]["account"] == account


# ── 内容日历 ──────────────────────────────────────────────────────────
def test_calendar_passes_account_to_log_and_tracks_gaps_per_account(tmp_path, capsys, monkeypatch, second_xhs):
    calendar = load(SHARED / "calendar_ops.py")
    data = tmp_path / "schedule.json"
    calls = []
    monkeypatch.setattr(calendar.subprocess, "run", lambda cmd, **_: calls.append(cmd))
    assert calendar.record_publish("xiaohongshu", "小号发的", account=second_xhs, data_path=data)
    assert calls[0][calls[0].index("--account") + 1] == second_xhs

    items = json.loads(data.read_text(encoding="utf-8"))
    assert items[0]["account"] == second_xhs
    old = (datetime.now() - timedelta(days=9)).strftime("%Y-%m-%d")
    items.append({"id": "o", "title": "旧", "date": old, "platform": "小红书", "status": "published"})
    data.write_text(json.dumps(items), encoding="utf-8")

    context = run_json(calendar, ["--data", data, "context"], capsys)
    assert {row["account"]: row["days_since_last"] for row in context["per_platform"]} == {
        "xiaohongshu": 9, second_xhs: 0}
    assert [line.split(" ")[0] for line in context["suggestions"]] == ["「小红书」已"]
    assert run_json(calendar, ["--data", data, "list", "--account", second_xhs], capsys)["count"] == 1


# ── 发帖频率 ──────────────────────────────────────────────────────────
@pytest.fixture
def gate(tmp_path, monkeypatch):
    module = load(SHARED / "cadence_gate.py")
    monkeypatch.setattr(module, "ACCOUNTS_FILE", tmp_path / "intl-accounts.json")
    monkeypatch.setattr(module, "LOG_FILE", tmp_path / "publish-log.json")
    return module


def run_gate(gate, monkeypatch, capsys, *argv):
    monkeypatch.setattr(sys, "argv", ["cadence_gate.py", *argv])
    code = gate.main()
    return code, json.loads(capsys.readouterr().out)


def test_posting_limits_are_counted_per_account(gate, monkeypatch, capsys):
    today = datetime.now().date().isoformat()
    run_gate(gate, monkeypatch, capsys, "account", "--platform", "x", "--created", today, "--handle", "@main")
    run_gate(gate, monkeypatch, capsys, "record", "--platform", "x", "--title", "主号发的")
    second = registry.add("twitter-x", "英文号")["id"]
    run_gate(gate, monkeypatch, capsys, "account", "--platform", "x", "--created", today, "--account", second)

    assert set(json.loads(gate.ACCOUNTS_FILE.read_text())) == {"x", second}
    assert run_gate(gate, monkeypatch, capsys, "check", "--platform", "x",
                    "--account", "twitter-x")[0] == gate.EXIT_WAIT
    assert run_gate(gate, monkeypatch, capsys, "check", "--platform", "x", "--account", second)[0] == gate.EXIT_ALLOW
    _code, rows = run_gate(gate, monkeypatch, capsys, "plan", "--platform", "x")
    assert [(row["account"], row["can_post_now"]) for row in rows] == [("x", "wait"), (second, "allow")]
    with pytest.raises(SystemExit, match="有 2 个账号"):
        run_gate(gate, monkeypatch, capsys, "check", "--platform", "x")
    # 登记簿里没有的平台不受影响
    assert run_gate(gate, monkeypatch, capsys, "check", "--platform", "linkedin")[1]["account"] == "linkedin"


@pytest.mark.parametrize("script", ["skill-x-reply/scripts/x_reply.py", "skill-x-reply/scripts/x_auto.py",
                                    "skill-x-publisher/scripts/x_post.py"])
def test_x_scripts_selftest(script, tmp_path):
    result = subprocess.run([sys.executable, str(BUILTIN / script), "selftest"], capture_output=True, text=True,
                            timeout=50)
    assert result.returncode == 0, result.stdout + result.stderr


def test_x_reply_files_are_separate_and_auto_post_refuses_other_accounts(tmp_path, monkeypatch):
    monkeypatch.setenv("EASEL_ROOT", str(tmp_path))
    reply = load(BUILTIN / "skill-x-reply/scripts/x_reply.py")
    post = load(BUILTIN / "skill-x-publisher/scripts/x_post.py")
    assert reply._paths()[0].name == "x-targets.json"
    second = registry.add("twitter-x", "英文号")["id"]
    monkeypatch.setenv(registry.ENV_ACCOUNT, second)
    assert reply._paths()[0].name == f"x-targets--{second[-6:]}.json"
    with pytest.raises(SystemExit, match="手动发"):
        post._require_default_account()


# ── 数据快照与复盘 ────────────────────────────────────────────────────
def test_snapshots_and_trend_do_not_mix_accounts(tmp_path, monkeypatch, capsys, second_xhs):
    track = load(BUILTIN / "skill-data-tracker/scripts/track.py")
    monkeypatch.setattr(track, "SNAP_ROOT", tmp_path / "snapshots")
    monkeypatch.setattr(track, "LEGACY_SNAP_ROOT", tmp_path / "legacy")

    def snap(account, date, followers, platform="xiaohongshu"):
        return run_json(track, ["snapshot", "--profile", "职场", "--platform", platform, "--date", date,
                                "--followers", followers, *(["--account", account] if account else [])], capsys)

    snap("xiaohongshu", "2026-07-01", 1000)
    snap("", "2026-07-01", 7, "douyin")
    small = snap(second_xhs, "2026-07-01", 10)
    assert Path(small["path"]).parent.name == second_xhs
    assert small["delta_vs_last"] is None
    assert snap("xiaohongshu", "2026-07-02", 1100)["delta_vs_last"]["followers"] == 100
    assert snap(second_xhs, "2026-07-02", 15)["delta_vs_last"]["followers"] == 5

    trend = ["trend", "--profile", "职场", "--platform", "xiaohongshu"]
    with pytest.raises(SystemExit, match="多个账号的快照"):
        track.main(trend)
    assert run_json(track, [*trend, "--account", second_xhs], capsys)["current"] == 15

    output = tmp_path / "follower-log.json"
    track.cmd_export_followers(argparse.Namespace(profile=None, platform="xiaohongshu", output=str(output)))
    capsys.readouterr()
    rows = json.loads(output.read_text(encoding="utf-8"))["snapshots"]
    assert sorted((row["account"], row["followers"]) for row in rows) == [
        ("xiaohongshu", 1000), ("xiaohongshu", 1100), (second_xhs, 10), (second_xhs, 15)]


def test_growth_is_attributed_to_the_same_account(second_xhs):
    analyze = load(BUILTIN / "skill-publish-analytics/scripts/analyze.py")

    def snap(day, followers, **extra):
        return {"recorded_at": f"2026-07-0{day}", "platform": "xiaohongshu", "followers": followers, **extra}

    def post(**extra):
        return {"id": 1, "platform": "小红书", "published_at": "2026-07-01T08:00:00", **extra}

    snaps = {"snapshots": [snap(1, 1000, profile="职场"), snap(2, 1100, profile="职场"),
                           snap(1, 10, profile="职场", account=second_xhs),
                           snap(2, 15, profile="职场", account=second_xhs)]}

    def delta(entry):
        return analyze.analyze_growth([entry], snaps)["ranking"][0]["delta_24h"]

    assert delta(post(profile="职场")) == 100
    assert delta(post(profile="职场", account="xiaohongshu")) == 100
    assert delta(post(profile="职场", account=second_xhs)) == 5
    # 一个账号绑多个画像：快照记在另一个画像名下也算这个账号的
    assert delta(post(profile="读书", account=second_xhs)) == 5
    assert delta(post(profile="读书")) is None
