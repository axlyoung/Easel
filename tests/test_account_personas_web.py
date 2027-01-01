"""账号页接口：多账号增删改、画像绑定，以及登录/发布落到正确的账号。"""
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import account_registry as reg
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "web"))

import app as web  # noqa: E402

from easel import persona  # noqa: E402


@pytest.fixture()
def client(tmp_path, monkeypatch):
    profiles = tmp_path / "profiles"
    for name in ("甲", "乙"):
        (profiles / name).mkdir(parents=True)
    monkeypatch.setattr(web, "PROFILES_DIR", profiles)
    monkeypatch.setattr(persona, "PROFILES_DIR", profiles)
    monkeypatch.setattr(web, "OUTPUTS_DIR", tmp_path)
    monkeypatch.setattr(web, "LOGIN_DIR", tmp_path / "_login")
    monkeypatch.setattr(web, "PUBLISH_DIR", tmp_path / "_publish")
    monkeypatch.setattr(web, "SCHEDULE_FILE", tmp_path / "_schedule.json")
    monkeypatch.setattr(web, "BROWSER_PROFILES", tmp_path / "browser")
    monkeypatch.setattr(web, "WECHAT_CONFIG_YAML", tmp_path / "wechat.yaml")
    monkeypatch.setattr(web, "LOGIN_PROCESSES", {})
    monkeypatch.setattr(web, "_require_automated_publishing", lambda: None)
    with web._WHOAMI_LOCK:
        web._WHOAMI_CACHE.clear()
        web._WHOAMI_FAILURES.clear()
    local = "http://127.0.0.1:7860"
    with TestClient(web.app, base_url=local, client=("127.0.0.1", 51234), headers={"Origin": local}) as c:
        yield c


def create(client, platform="zhihu", label="小号", personas=()):
    response = client.post("/api/accounts", json={"platform": platform, "label": label, "personas": list(personas)})
    assert response.status_code == 200, response.text
    return response.json()


def test_accounts_can_be_added_bound_and_deleted(client):
    extra = create(client, personas=["甲"])
    assert client.patch(f"/api/accounts/{extra['id']}", json={"personas": ["甲", "乙"]}).json()["personas"] == ["乙", "甲"]
    assert client.patch("/api/accounts/zhihu", json={"label": "主号", "personas": ["甲"]}).status_code == 200
    zhihu = [item for item in client.get("/api/accounts").json() if item["platform"] == "zhihu"]
    assert [(item["label"], item["isDefault"], set(item["personas"])) for item in zhihu] == [
        ("主号", True, {"甲"}), ("小号", False, {"甲", "乙"})]
    assert client.delete("/api/accounts/zhihu").status_code == 400
    assert client.delete(f"/api/accounts/{extra['id']}").status_code == 200
    assert client.get(f"/api/login/{extra['id']}/status").status_code == 404


@pytest.mark.parametrize("request_body, status", [
    ({"platform": "zhihu", "label": ""}, 400),
    ({"platform": "zhihu", "label": "x", "personas": ["不存在"]}, 400),
    ({"platform": "nope", "label": "x"}, 404),
])
def test_bad_account_requests_are_explained(client, request_body, status):
    response = client.post("/api/accounts", json=request_body)
    assert response.status_code == status and response.json()["detail"]


@pytest.mark.parametrize("account", ["zhihu--", "zhihu--a1b2c3", "zhihu--..", "nope"])
def test_unknown_accounts_are_not_found(client, account):
    assert client.post(f"/api/login/{account}").status_code == 404
    assert client.post(f"/api/logout/{account}").status_code == 404


def test_login_and_logout_touch_only_the_chosen_account(client, monkeypatch, tmp_path):
    extra = create(client)["id"]
    started = {}

    def popen(cmd, **kwargs):
        started.update(cmd=cmd, env=kwargs["env"])
        return SimpleNamespace(poll=lambda: None, terminate=lambda: None, wait=lambda timeout: None)

    monkeypatch.setattr(web.subprocess, "Popen", popen)
    web._write_login_marker("zhihu", "success")
    assert client.post(f"/api/login/{extra}").status_code == 200
    assert started["env"][reg.ENV_ACCOUNT] == extra
    assert str(tmp_path / "_login" / f"{extra}.json") in started["cmd"]
    web._write_login_marker(extra, "success")
    default_dir, extra_dir = web.BROWSER_PROFILES / "ZhihuProfile", web.BROWSER_PROFILES / f"ZhihuProfile--{extra[-6:]}"
    default_dir.mkdir(parents=True)
    extra_dir.mkdir()
    assert client.post(f"/api/logout/{extra}").status_code == 200
    assert default_dir.is_dir() and not extra_dir.exists()
    state = {item["id"]: item["loggedIn"] for item in client.get("/api/accounts").json()}
    assert state["zhihu"] is True and state[extra] is False


def test_wechat_credentials_are_kept_per_account(client, monkeypatch):
    pytest.importorskip("yaml")
    monkeypatch.setattr(web, "_wechat_verify_token", lambda account: (True, "OK"))
    extra = create(client, "wechat-oa", "副号")["id"]
    for account, app_id in (("wechat-oa", "wx-one"), (extra, "wx-two")):
        assert client.post(f"/api/accounts/{account}/credentials", json={"appId": app_id, "appSecret": "s"}).json()["ok"]
    assert web._wechat_web_account()["app_id"] == "wx-one"
    assert web._wechat_web_account(extra)["app_id"] == "wx-two"
    client.delete(f"/api/accounts/{extra}")
    assert web._wechat_web_account()["app_id"] == "wx-one"


def test_publish_uses_the_account_and_refuses_another_personas_account(client, monkeypatch):
    mine = create(client, personas=["甲"])["id"]
    runs = []

    def run(cmd, **kwargs):
        runs.append((cmd, kwargs["env"]))
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(web.subprocess, "run", run)
    monkeypatch.setattr(web, "_record_successful_publish", lambda *args, **kwargs: None)
    body = {"title": "标题", "body": "正文"}
    assert client.post(f"/api/publish/{mine}", json={**body, "persona": "乙"}).status_code == 409
    assert client.post("/api/publish/zhihu", json={**body, "persona": "甲"}).status_code == 409
    assert runs == []
    assert client.post(f"/api/publish/{mine}", json={**body, "persona": "甲"}).json()["ok"]
    assert runs[0][1][reg.ENV_ACCOUNT] == mine
    assert client.post("/api/publish/zhihu", json={**body, "persona": "乙"}).json()["ok"]
    assert runs[1][1][reg.ENV_ACCOUNT] == "zhihu"


def test_analytics_lists_and_fetches_each_account(client, monkeypatch):
    extra = create(client)["id"]
    platforms = client.get("/api/analytics/platforms").json()
    assert [item["id"] for item in platforms if item["platform"] == "zhihu"] == ["zhihu", extra]

    def command(cmd, env, timeout):
        assert env[reg.ENV_ACCOUNT] == extra and "zhihu" in cmd
        return SimpleNamespace(returncode=0, stderr="", stdout=json.dumps({
            "platform": "zhihu", "loggedIn": True, "followers": 3}))

    monkeypatch.setattr(web, "_run_analytics_command", command)
    assert client.get(f"/api/analytics/{extra}").json()["followers"] == 3


def test_deleting_a_persona_releases_its_accounts(client):
    extra = create(client, personas=["甲", "乙"])["id"]
    assert client.delete("/api/persona/甲").status_code == 200
    assert reg.get(extra)["personas"] == ["乙"]


def test_chat_tells_the_agent_which_account_belongs_to_the_persona(client):
    before = persona.persona_prefix("甲")
    assert reg.ENV_ACCOUNT not in before
    extra = create(client, personas=["甲"])["id"]
    assert persona.persona_prefix("甲").startswith(before)
    assert f"{reg.ENV_ACCOUNT}={extra}" in persona.persona_prefix("甲")


def test_publish_record_and_schedule_keep_the_account(client, monkeypatch):
    extra = create(client, label="小号")["id"]
    import calendar_ops
    forwarded = []
    monkeypatch.setattr(calendar_ops, "_forward_publish_log", lambda *args: forwarded.append(args))
    web._record_successful_publish(extra, "标题", "正文", web.LOGIN_RUNNERS["zhihu"], "甲")
    assert forwarded[0][-2:] == ("甲", extra)
    item = client.get("/api/schedule").json()[0]
    assert (item["account"], item["profile"]) == (extra, "甲")

    def put(**changes):
        body = {"title": "标题", "date": item["date"], "platform": "知乎", "status": "published", **changes}
        return client.put(f"/api/schedule/{item['id']}", json=body).json()["account"]

    assert put() == extra                       # 没传账号 → 不改
    assert put(account="zhihu") == "zhihu"
    assert put(account=extra) == extra
    assert put(platform="抖音") == ""            # 换了平台，账号不再成立

    def post(**fields):
        return client.post("/api/schedule", json={"title": "t", "date": "2026-07-01", **fields}).json()["account"]

    assert post(platform="知乎", account=extra) == extra
    assert post(platform="小红书", account=extra) == ""
    assert post(platform="知乎") == ""


@pytest.mark.parametrize("platform", list(web.LOGIN_RUNNERS))
def test_every_publish_platform_name_is_known_to_the_registry(platform):
    assert reg.platform_code(web.LOGIN_RUNNERS[platform]["name"]) == platform
