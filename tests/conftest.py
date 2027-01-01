import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "shared" / "scripts"))

import account_registry  # noqa: E402


@pytest.fixture(autouse=True)
def isolated_account_registry(tmp_path, monkeypatch):
    """测试不读写本机真实的账号登记簿。"""
    monkeypatch.setattr(account_registry, "REGISTRY_FILE", tmp_path / "_accounts.json")
    monkeypatch.delenv(account_registry.ENV_ACCOUNT, raising=False)
