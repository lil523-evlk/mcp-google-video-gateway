import os

os.environ.setdefault("MCP_SECRET_TOKEN", "test-token")

import pytest
from starlette.testclient import TestClient

from app.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


def test_health_is_public(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_mcp_requires_bearer_token(client):
    response = client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert response.status_code == 401


def test_mcp_accepts_bearer_token(client):
    response = client.post(
        "/mcp",
        headers={"Authorization": "Bearer test-token", "Accept": "application/json, text/event-stream"},
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
    )
    assert response.status_code == 200
    assert "youtube__upload_video" in response.text
    assert "gdrive__upload_file" in response.text
    assert "video__generate_video" in response.text


def test_root_post_alias_accepts_bearer_token(client):
    response = client.post(
        "/",
        headers={"Authorization": "Bearer test-token", "Accept": "application/json, text/event-stream"},
        json={"jsonrpc": "2.0", "id": 2, "method": "initialize", "params": {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "clientInfo": {"name": "test", "version": "1"},
        }},
    )
    assert response.status_code == 200
    assert response.json()["result"]["serverInfo"]["name"] == "render-mcp-gateway"
