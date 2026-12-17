from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from mansa_agents.settings import get_settings


@pytest.fixture
def client(tmp_path, monkeypatch) -> Iterator[TestClient]:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{tmp_path}/test.db")
    monkeypatch.setenv("OFFICE_SHARED_SECRET", "s3cret")
    get_settings.cache_clear()
    from mansa_agents.main import app

    with TestClient(app) as test_client:
        yield test_client
    get_settings.cache_clear()


def test_health(client: TestClient) -> None:
    assert client.get("/health").json() == {"ok": True}


def test_runs_need_the_shared_secret(client: TestClient) -> None:
    assert client.get("/runs/x").status_code == 401
    assert client.get("/runs/x", headers={"X-Office-Secret": "wrong"}).status_code == 401
    assert client.get("/runs/x", headers={"X-Office-Secret": "s3cret"}).status_code == 404


def test_only_pdf_and_excel_are_accepted(client: TestClient) -> None:
    response = client.post(
        "/runs",
        headers={"X-Office-Secret": "s3cret"},
        data={"agent": "purchasing", "task": "po-intake"},
        files={"file": ("order.docx", b"x")},
    )
    assert response.status_code == 415


def test_unknown_task_is_404(client: TestClient) -> None:
    response = client.post(
        "/runs",
        headers={"X-Office-Secret": "s3cret"},
        data={"agent": "sales", "task": "po-intake"},
        files={"file": ("order.pdf", b"%PDF")},
    )
    assert response.status_code == 404


def test_claude_client_uses_the_key_from_settings() -> None:
    from pydantic import SecretStr

    from mansa_agents.settings import Settings

    client = Settings(anthropic_api_key=SecretStr("sk-ant-test")).claude_client()
    assert client.api_key == "sk-ant-test"


def test_claude_client_without_a_key_is_a_clear_error() -> None:
    import pytest

    from mansa_agents.settings import Settings

    with pytest.raises(RuntimeError, match="ANTHROPIC_API_KEY"):
        Settings(_env_file=None, anthropic_api_key="").claude_client()
