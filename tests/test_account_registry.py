"""账号登记簿：同平台多账号 + 与画像多对多绑定，以及各脚本是否用对登录态。"""
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import account_registry as reg
import pytest

ROOT = Path(__file__).resolve().parents[1]
SHARED = ROOT / "skills/shared/scripts"


def load(path: Path):
    spec = importlib.util.spec_from_file_location(f"account_{path.stem}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_without_extra_accounts_every_platform_keeps_its_original_login():
    accounts = reg.list_accounts()
    assert [item["id"] for item in accounts] == list(reg.PLATFORM_NAMES)
    assert reg.active_account("zhihu") == "zhihu"
    assert reg.active_path("zhihu", Path("/p/ZhihuProfile")) == Path("/p/ZhihuProfile")
    assert reg.persona_note("甲") == ""


def test_accounts_and_personas_bind_many_to_many():
    first = reg.add("xiaohongshu", "评测号", ["甲", "乙"])
    second = reg.add("xiaohongshu", "生活号", ["甲"])
    assert [item["id"] for item in reg.usable_accounts("xiaohongshu", "甲")] == [first["id"], second["id"]]
    assert [item["id"] for item in reg.usable_accounts("xiaohongshu", "乙")] == [first["id"]]
    # 没绑任何账号的画像只能用没绑画像的账号（这里是默认账号），看不到别人的
    assert [item["id"] for item in reg.usable_accounts("xiaohongshu", "丙")] == ["xiaohongshu"]
    reg.update("xiaohongshu", personas=["甲"])
    assert reg.usable_accounts("xiaohongshu", "丙") == []


def test_script_refuses_to_guess_between_accounts(monkeypatch):
    extra = reg.add("zhihu", "小号")["id"]
    with pytest.raises(SystemExit, match="2 个账号") as error:
        reg.active_account("zhihu")
    assert extra in str(error.value)
    assert reg.active_account("douyin") == "douyin"
    monkeypatch.setenv(reg.ENV_ACCOUNT, extra)
    assert reg.active_path("zhihu", Path("/p/ZhihuProfile")).name == f"ZhihuProfile--{extra[-6:]}"
    with pytest.raises(SystemExit, match="不是抖音的账号"):
        reg.active_account("douyin")
    reg.remove(extra)
    with pytest.raises(SystemExit, match="已删除"):
        reg.active_account("zhihu")


def test_damaged_registry_never_falls_back_to_the_default_account():
    reg.REGISTRY_FILE.write_text("{broken", encoding="utf-8")
    with pytest.raises(SystemExit, match="读取失败"):
        reg.active_account("zhihu")
    with pytest.raises(reg.AccountError):
        reg.add("zhihu", "小号")


@pytest.mark.parametrize("account", [
    "", "nope", "zhihu--", "zhihu--../../x", "zhihu--ABCDEF", "zhihu--a1b2c3/..", "../zhihu", "zhihu--a1b2c3\n"])
def test_invalid_account_ids_are_rejected(account):
    with pytest.raises(reg.AccountError):
        reg.path_for(account, Path("x"))


def test_labels_and_default_account_rules():
    with pytest.raises(reg.AccountError, match="备注名"):
        reg.add("zhihu", "  ")
    with pytest.raises(reg.AccountError, match="不能超过"):
        reg.add("zhihu", "长" * 31)
    with pytest.raises(reg.AccountError, match="不能删除"):
        reg.remove("zhihu")
    extra = reg.add("zhihu", "小号", ["甲"])["id"]
    with pytest.raises(reg.AccountError, match="不能为空"):
        reg.update(extra, label="")
    assert reg.update(extra, label="新名")["personas"] == ["甲"]
    reg.drop_persona("甲")
    assert reg.get(extra)["personas"] == []


def test_persona_note_lists_only_its_own_accounts():
    mine = reg.add("xiaohongshu", "评测号", ["甲"])["id"]
    other = reg.add("douyin", "别人的号", ["乙"])["id"]
    note = reg.persona_note("甲")
    assert f"{reg.ENV_ACCOUNT}={mine}" in note and "评测号" in note
    assert other not in note and "别人的号" not in note
    assert "绑定的平台账号：无" in reg.persona_note("丙")


def test_list_command_filters_by_persona(capsys):
    mine = reg.add("zhihu", "小号", ["甲"])["id"]
    assert reg.main(["list", "--platform", "zhihu", "--persona", "甲"]) == 0
    assert [item["id"] for item in json.loads(capsys.readouterr().out)] == [mine]


def test_every_script_uses_the_chosen_accounts_login(monkeypatch):
    def check(platform, default_name, resolve):
        assert resolve().name == default_name
        account = reg.add(platform, "小号")["id"]
        monkeypatch.setenv(reg.ENV_ACCOUNT, account)
        expected = reg.path_for(account, Path(default_name)).name
        assert expected != default_name and resolve().name == expected
        monkeypatch.delenv(reg.ENV_ACCOUNT)
        with pytest.raises(SystemExit):
            resolve()
        reg.remove(account)

    xhs, comment = load(SHARED / "xhs_publish.py"), load(SHARED / "xhs_comment.py")
    douyin, mp = load(SHARED / "douyin_publish.py"), load(SHARED / "weixin_mp_stats.py")
    stats, web = load(SHARED / "account_stats.py"), load(SHARED / "web_publisher.py")
    toutiao = load(ROOT / "skills/builtin/skill-toutiao-publisher/scripts/toutiao_publish.py")
    check("xiaohongshu", "XiaohongshuProfile", lambda: xhs._profile_dir(None))
    check("xiaohongshu", "XiaohongshuProfile", lambda: comment._profile_dir(None))
    check("douyin", "DouyinProfile", lambda: douyin._profile_dir(None))
    check("douyin", "douyin.code", lambda: douyin._default_login_file(".code"))
    check("wechat-oa", "WeixinMpProfile", lambda: mp._profile_dir(None))
    check("toutiao", "ToutiaoProfile", toutiao._profile_dir)
    for platform in stats.PLATFORMS:
        check(platform, stats.PLATFORMS[platform]["profile"], lambda: stats._profile_dir(platform, None))
        check(platform, f"{platform}.jsonl", lambda: stats._history_path(platform))
    for platform in set(web.PLATFORMS) & set(reg.PLATFORM_NAMES):
        check(platform, web.PLATFORMS[platform]["profile"], lambda: web._profile_dir(platform, None))


def test_bilibili_commands_switch_the_cookie_even_when_named_explicitly(monkeypatch):
    upload = load(ROOT / "skills/builtin/skill-bilibili-upload/scripts/bili_upload.py")
    account = reg.add("bilibili", "小号")["id"]
    monkeypatch.setenv(reg.ENV_ACCOUNT, account)
    assert reg.active_bili_cookie(None) == ROOT / f"cookies--{account[-6:]}.json"
    assert reg.active_bili_cookie("cookies.json").name == f"cookies--{account[-6:]}.json"
    assert reg.active_bili_cookie("/x/other.json") == Path("/x/other.json")
    started = []
    monkeypatch.setattr(upload, "_has_biliup", lambda: True)
    monkeypatch.setattr(upload.subprocess, "call", lambda cmd, env: started.append(cmd) or 0)
    assert upload.cmd_login(SimpleNamespace(cookie="cookies.json")) == 0
    assert started[0][2] == f"cookies--{account[-6:]}.json"


def test_wechat_api_mode_reads_the_chosen_accounts_credentials(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "skills/builtin/skill-wechat-publisher/scripts"))
    config = load(ROOT / "skills/builtin/skill-wechat-publisher/scripts/config.py")
    monkeypatch.setattr(config, "_load_config_yaml", lambda: {"default": "web", "accounts": {
        "web": {"app_id": "one", "app_secret": "s"}, "web--a1b2c3": {"app_id": "two", "app_secret": "s"}}})
    assert config.get_config()["account_key"] == "web"
    monkeypatch.setenv(reg.ENV_ACCOUNT, "wechat-oa--a1b2c3")
    assert config.get_config()["account_key"] == "web--a1b2c3"
