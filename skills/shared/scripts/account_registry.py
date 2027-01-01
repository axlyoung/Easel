#!/usr/bin/env python3
"""account_registry.py — 发布账号登记簿：一个平台可以有多个账号，账号与画像多对多绑定。

账号标识（account id）：
  xiaohongshu            平台的默认账号（只用一个账号时就是它，登录态路径与从前完全一致）
  xiaohongshu--a1b2c3    追加的账号，登录态/二维码/cookie/数据历史都带同样的后缀，互不影响

脚本通过环境变量 EASEL_ACCOUNT 得知该用哪个账号。平台有多个账号却没指定时直接退出，
宁可不发，也不能发到别人的号上。

用法：
  account_registry.py list [--platform xiaohongshu] [--persona 画像名]
  EASEL_ACCOUNT=xiaohongshu--a1b2c3 python skills/shared/scripts/xhs_publish.py whoami
"""
from __future__ import annotations

import argparse
import json
import os
import re
import secrets
import sys
import threading
import time
from pathlib import Path



def _find_root() -> Path:
    """项目根。技能同步到 Agent 工作区后目录会少一层，所以按标记找，不数层数：
    找错了会读不到登记簿，误以为平台只有默认账号。"""
    env = os.environ.get("EASEL_ROOT")
    if env:
        return Path(env)
    here = Path(__file__).resolve()
    return next((parent for parent in here.parents
                 if (parent / "outputs").exists() or (parent / "setup.sh").exists()), here.parents[3])


PROJECT_ROOT = _find_root()
REGISTRY_FILE = PROJECT_ROOT / "outputs" / "_accounts.json"
ENV_ACCOUNT = "EASEL_ACCOUNT"

PLATFORM_NAMES = {
    "xiaohongshu": "小红书", "douyin": "抖音", "kuaishou": "快手", "weixin-channels": "微信视频号",
    "zhihu": "知乎", "juejin": "掘金", "twitter-x": "推特 X", "bilibili": "B站",
    "toutiao": "今日头条", "wechat-oa": "微信公众号",
}
# 发布记录、快照里平台有中文名、代码、简称几种写法，统一认到登记簿的平台代码。
_PLATFORM_ALIASES = {
    **{name.lower(): code for code, name in PLATFORM_NAMES.items()},
    "x": "twitter-x", "twitter": "twitter-x", "推特": "twitter-x", "xhs": "xiaohongshu",
    "redbook": "xiaohongshu", "视频号": "weixin-channels", "wechat_channels": "weixin-channels",
    "公众号": "wechat-oa", "wechat": "wechat-oa", "哔哩哔哩": "bilibili", "头条": "toutiao",
}
MAX_LABEL = 30
_ID_RE = re.compile(r"([a-z]+(?:-[a-z]+)*)(?:--([0-9a-f]{6}))?")
_LOCK = threading.RLock()


class AccountError(ValueError):
    """账号不存在、标识非法或参数不合规；消息可直接给用户看。"""


def split_id(account: str) -> tuple[str, str]:
    """账号标识 → (平台, 后缀)。默认账号后缀为空；格式不对就报错（标识会拼进文件名）。"""
    match = _ID_RE.fullmatch(account or "")
    if not match or match.group(1) not in PLATFORM_NAMES:
        raise AccountError(f"账号标识不存在：{account}")
    return match.group(1), match.group(2) or ""


def _load() -> dict[str, dict]:
    try:
        data = json.loads(REGISTRY_FILE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as error:
        # 不能当成「没有其它账号」：那样会悄悄退回默认账号，发错号。
        raise AccountError(f"账号登记文件读取失败：{REGISTRY_FILE}（{error}）") from error
    accounts = data.get("accounts") if isinstance(data, dict) else None
    if not isinstance(accounts, dict):
        raise AccountError(f"账号登记文件格式不对：{REGISTRY_FILE}")
    return accounts


def _save(accounts: dict[str, dict]) -> None:
    REGISTRY_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = REGISTRY_FILE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps({"version": 1, "accounts": accounts}, ensure_ascii=False, indent=2),
                   encoding="utf-8")
    os.replace(tmp, REGISTRY_FILE)


def _clean_label(label: str) -> str:
    label = " ".join((label or "").split())
    if len(label) > MAX_LABEL:
        raise AccountError(f"备注名不能超过 {MAX_LABEL} 个字")
    return label


def _view(account: str, record: dict) -> dict:
    platform, suffix = split_id(account)
    return {"id": account, "platform": platform, "isDefault": not suffix,
            "label": record.get("label") or "", "personas": list(record.get("personas") or [])}


def list_accounts(platform: str | None = None) -> list[dict]:
    """全部账号：每个平台先列默认账号，再按添加顺序列其余账号。"""
    records = _load()
    out = []
    for name in PLATFORM_NAMES:
        if platform and name != platform:
            continue
        out.append(_view(name, records.get(name, {})))
        out.extend(_view(key, records[key]) for key in records if key.startswith(f"{name}--"))
    return out


def get(account: str) -> dict:
    """取一个账号；追加的账号必须登记过。"""
    _platform, suffix = split_id(account)
    records = _load()
    if suffix and account not in records:
        raise AccountError(f"账号不存在或已删除：{account}")
    return _view(account, records.get(account, {}))


def add(platform: str, label: str, personas: list[str] | None = None) -> dict:
    """给平台追加一个账号（还未登录），返回登记结果。"""
    if platform not in PLATFORM_NAMES:
        raise AccountError(f"未知平台：{platform}")
    label = _clean_label(label)
    if not label:
        raise AccountError("请给新账号起个备注名，方便和其它账号区分")
    with _LOCK:
        records = _load()
        account = f"{platform}--{secrets.token_hex(3)}"
        while account in records:
            account = f"{platform}--{secrets.token_hex(3)}"
        records[account] = {"label": label, "personas": sorted(set(personas or [])),
                            "createdAt": int(time.time())}
        _save(records)
    return _view(account, records[account])


def update(account: str, label: str | None = None, personas: list[str] | None = None) -> dict:
    """改备注名 / 绑定的画像；参数为 None 表示不改。"""
    with _LOCK:
        get(account)
        records = _load()
        record = records.setdefault(account, {})
        if label is not None:
            label = _clean_label(label)
            if not label and split_id(account)[1]:
                raise AccountError("备注名不能为空")
            record["label"] = label
        if personas is not None:
            record["personas"] = sorted(set(personas))
        _save(records)
    return _view(account, record)


def remove(account: str) -> None:
    """注销追加的账号。默认账号只能退出登录，不能删。"""
    if not split_id(account)[1]:
        raise AccountError("平台的默认账号不能删除，可以退出登录")
    with _LOCK:
        get(account)
        records = _load()
        del records[account]
        _save(records)


def drop_persona(persona: str) -> None:
    """画像被删除后，从所有账号的绑定里去掉它。"""
    with _LOCK:
        records = _load()
        changed = False
        for record in records.values():
            if persona in (record.get("personas") or []):
                record["personas"] = [name for name in record["personas"] if name != persona]
                changed = True
        if changed:
            _save(records)


def usable_accounts(platform: str, persona: str = "") -> list[dict]:
    """某画像在某平台能用的账号：绑定了它的优先；一个都没有时用没绑任何画像的账号。
    绑给了别的画像的账号不会出现。不指定画像则返回全部。"""
    accounts = list_accounts(platform)
    if not persona:
        return accounts
    bound = [item for item in accounts if persona in item["personas"]]
    return bound or [item for item in accounts if not item["personas"]]


def describe(account: dict) -> str:
    name = PLATFORM_NAMES[account["platform"]]
    label = account["label"] or ("默认账号" if account["isDefault"] else "")
    return f"{name}「{label}」" if label else name


def platform_code(platform: str) -> str:
    """平台的任意写法 → 登记簿的平台代码；登记簿里没有的平台（如 LinkedIn）返回空。"""
    name = (platform or "").strip().lower()
    return name if name in PLATFORM_NAMES else _PLATFORM_ALIASES.get(name, "")


def requested_account(explicit: str | None = "") -> str:
    """调用方点名的账号（参数优先，其次 EASEL_ACCOUNT），没点名返回空。"""
    chosen = (explicit or os.environ.get(ENV_ACCOUNT) or "").strip()
    return get(chosen)["id"] if chosen else ""


def resolve_account(platform: str, explicit: str | None = "") -> str:
    """该平台这次用哪个账号。指定错了或该指定没指定就报错，绝不猜；没有登记的平台返回空。"""
    code = platform_code(platform)
    if not code:
        if explicit:
            raise AccountError(f"{platform}不支持多个账号，不用指定")
        return ""
    chosen = requested_account(explicit)
    if chosen:
        if split_id(chosen)[0] != code:
            raise AccountError(f"{ENV_ACCOUNT}={chosen} 不是{PLATFORM_NAMES[code]}的账号")
        return chosen
    accounts = list_accounts(code)
    if len(accounts) > 1:
        options = "\n".join(
            f"  {ENV_ACCOUNT}={item['id']}  {describe(item)}"
            f"  画像：{'、'.join(item['personas']) or '未绑定'}" for item in accounts)
        raise AccountError(f"{PLATFORM_NAMES[code]}有 {len(accounts)} 个账号，"
                           f"请用环境变量指定要用哪一个：\n{options}")
    return code


def active_account(platform: str, explicit: str | None = "") -> str:
    """resolve_account 的命令行版：出错直接退出。"""
    try:
        return resolve_account(platform, explicit)
    except AccountError as error:
        raise SystemExit(f"ERROR: {error}") from error


def account_of(entry: dict) -> str:
    """一条记录（发布记录 / 排期 / 快照）属于哪个账号；没记账号的旧记录算平台的默认账号。"""
    return entry.get("account") or platform_code(entry.get("platform") or "")


def account_title(entry: dict) -> str:
    """记录所属账号的显示名。默认账号没起备注名时就是平台名，与从前一样。"""
    platform = entry.get("platform") or "未标平台"
    try:
        account = get(account_of(entry))
    except AccountError:
        return f"{platform}「已删除的账号」" if entry.get("account") else platform
    return f"{platform}「{account['label']}」" if account["label"] else platform


def path_for(account: str, path: Path) -> Path:
    """把默认账号的路径换成该账号的路径：ZhihuProfile → ZhihuProfile--a1b2c3，
    cookies.json → cookies--a1b2c3.json。默认账号原样返回。"""
    suffix = split_id(account)[1]
    if not suffix or path.stem.endswith(f"--{suffix}"):
        return path
    return path.with_name(f"{path.stem}--{suffix}{path.suffix}")


def active_path(platform: str, path: Path) -> Path:
    """当前账号（EASEL_ACCOUNT）对应的登录态路径。"""
    return path_for(active_account(platform), path)


def active_bili_cookie(explicit: str | None) -> Path:
    """B站 cookie 路径。文档里习惯写 --cookie cookies.json，这里同样换成当前账号的文件。"""
    path = Path(explicit).expanduser() if explicit else PROJECT_ROOT / "cookies.json"
    return active_path("bilibili", path) if path.name == "cookies.json" else path


def persona_note(persona: str) -> str:
    """拼进对话的账号说明；没有绑定也没有追加账号时为空，提示词与从前一样。"""
    accounts = list_accounts()
    bound = [item for item in accounts if persona in item["personas"]]
    if not bound and not any(not item["isDefault"] or item["personas"] for item in accounts):
        return ""
    listed = "；".join(f"{describe(item)} {ENV_ACCOUNT}={item['id']}" for item in bound)
    return (f"本画像绑定的平台账号：{listed or '无'}。"
            f"运行登录、发布、评论、数据脚本时，命令前必须带上对应的 {ENV_ACCOUNT}；"
            "同一平台列了多个账号时先问用户用哪个。没列出的平台先运行 "
            f"python skills/shared/scripts/account_registry.py list --platform <平台> --persona \"{persona}\" "
            "查可用账号，结果为空就告诉用户去「账号」页绑定，不要用其它画像的账号。")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="查看平台账号与画像的绑定关系")
    sub = parser.add_subparsers(dest="command", required=True)
    show = sub.add_parser("list", help="列出账号（JSON）；给了 --persona 只列该画像可用的")
    show.add_argument("--platform", choices=list(PLATFORM_NAMES))
    show.add_argument("--persona", default="")
    args = parser.parse_args(argv)
    platforms = [args.platform] if args.platform else list(PLATFORM_NAMES)
    try:
        accounts = [item for name in platforms for item in usable_accounts(name, args.persona)]
    except AccountError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print(json.dumps(accounts, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
