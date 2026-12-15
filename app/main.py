from __future__ import annotations

import asyncio
import json
import logging
import os
import secrets
import sys
import tempfile
from pathlib import Path
from typing import Any

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Mount, Route
from starlette.types import ASGIApp, Receive, Scope, Send

APP_NAME = "render-mcp-gateway"
logger = logging.getLogger(APP_NAME)
OAUTH_DIR = Path(os.getenv("OAUTH_RUNTIME_DIR", "/tmp/mcp-oauth"))
VIDEO_DIR = Path(os.getenv("VIDEO_RUNTIME_DIR", "/tmp/mcp-video"))
VIDEO_TIMEOUT = int(os.getenv("VIDEO_TIMEOUT_SECONDS", "120"))
MAX_SCRIPT_BYTES = int(os.getenv("VIDEO_MAX_SCRIPT_BYTES", "50000"))

YOUTUBE_SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
DRIVE_SCOPES = ["https://www.googleapis.com/auth/drive.file"]

# Render assigns the public hostname after deployment, so a static Host allowlist
# cannot be used here. DNS-rebinding protection is replaced by the mandatory
# constant-time Bearer check in BearerAuthMiddleware below.
mcp = FastMCP(
    APP_NAME,
    host="0.0.0.0",
    stateless_http=True,
    json_response=True,
    transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
)


def _required_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def _client_metadata(client_secret_path: Path) -> dict[str, Any]:
    data = json.loads(client_secret_path.read_text(encoding="utf-8"))
    block = data.get("installed") or data.get("web")
    if not block:
        raise ValueError("OAuth client JSON must contain an 'installed' or 'web' object")
    return block


def _google_credentials(service: str) -> Credentials:
    if service == "youtube":
        secret_name, token_name, filename, scopes = (
            "YOUTUBE_CLIENT_SECRET_JSON",
            "YOUTUBE_REFRESH_TOKEN",
            "youtube_client_secret.json",
            YOUTUBE_SCOPES,
        )
    elif service == "drive":
        secret_name, token_name, filename, scopes = (
            "GDRIVE_CLIENT_SECRET_JSON",
            "GDRIVE_REFRESH_TOKEN",
            "gdrive_client_secret.json",
            DRIVE_SCOPES,
        )
    else:
        raise ValueError(f"Unsupported Google service: {service}")

    refresh_token = _required_env(token_name)
    secret_path = OAUTH_DIR / filename
    if not secret_path.exists():
        raise RuntimeError(
            f"{secret_path} is missing. Set {secret_name} and restart the container."
        )
    metadata = _client_metadata(secret_path)
    return Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri=metadata.get("token_uri", "https://oauth2.googleapis.com/token"),
        client_id=metadata["client_id"],
        client_secret=metadata["client_secret"],
        scopes=scopes,
    )


@mcp.tool(name="youtube__upload_video")
def youtube_upload_video(
    video_path: str,
    title: str,
    description: str = "",
    privacy_status: str = "private",
    tags: list[str] | None = None,
    category_id: str = "22",
) -> dict[str, Any]:
    """Upload a local video file to YouTube using a stored OAuth refresh token."""
    if privacy_status not in {"private", "unlisted", "public"}:
        raise ValueError("privacy_status must be private, unlisted, or public")
    path = Path(video_path).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Video file not found: {path}")

    youtube = build("youtube", "v3", credentials=_google_credentials("youtube"))
    body = {
        "snippet": {
            "title": title,
            "description": description,
            "tags": tags or [],
            "categoryId": category_id,
        },
        "status": {"privacyStatus": privacy_status},
    }
    media = MediaFileUpload(str(path), chunksize=8 * 1024 * 1024, resumable=True)
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    response = None
    while response is None:
        _, response = request.next_chunk()
    return {
        "video_id": response["id"],
        "url": f"https://www.youtube.com/watch?v={response['id']}",
        "privacy_status": privacy_status,
    }


@mcp.tool(name="gdrive__upload_file")
def gdrive_upload_file(
    file_path: str,
    name: str | None = None,
    mime_type: str | None = None,
    parent_folder_id: str | None = None,
) -> dict[str, Any]:
    """Upload a local file to Google Drive using a stored OAuth refresh token."""
    path = Path(file_path).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(f"File not found: {path}")
    metadata: dict[str, Any] = {"name": name or path.name}
    if parent_folder_id:
        metadata["parents"] = [parent_folder_id]
    drive = build("drive", "v3", credentials=_google_credentials("drive"))
    media = MediaFileUpload(str(path), mimetype=mime_type, resumable=True)
    result = drive.files().create(body=metadata, media_body=media, fields="id,name,mimeType,webViewLink").execute()
    return result


@mcp.tool(name="video__generate_video")
def video_generate_video(script_python: str, output_filename: str = "generated.mp4") -> dict[str, Any]:
    """Run bounded Python video-generation code inside the ephemeral container.

    The script must create /tmp/mcp-video/output.mp4 or set OUTPUT_PATH to a
    file inside that directory. It runs without a shell, with a hard timeout,
    and the result disappears when the Render instance is recycled.
    """
    if not script_python.strip():
        raise ValueError("script_python cannot be empty")
    if len(script_python.encode("utf-8")) > MAX_SCRIPT_BYTES:
        raise ValueError(f"script_python exceeds {MAX_SCRIPT_BYTES} bytes")
    safe_name = Path(output_filename).name
    if not safe_name.endswith(".mp4"):
        raise ValueError("output_filename must end with .mp4")

    VIDEO_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
    output_path = VIDEO_DIR / safe_name
    script_path = VIDEO_DIR / "generate.py"
    script_path.write_text(
        "import os\n"
        f"OUTPUT_PATH = {str(output_path)!r}\n"
        + script_python
        + "\n",
        encoding="utf-8",
    )
    env = {
        "PATH": os.getenv("PATH", ""),
        "PYTHONUNBUFFERED": "1",
        "OUTPUT_PATH": str(output_path),
    }
    try:
        completed = awaitable_run_subprocess(script_path, env)
        if completed.returncode != 0:
            raise RuntimeError(f"Video script failed: {completed.stderr[-4000:]}")
        if not output_path.is_file():
            raise RuntimeError(f"Video script did not create {output_path}")
        return {"path": str(output_path), "size_bytes": output_path.stat().st_size}
    finally:
        script_path.unlink(missing_ok=True)


def awaitable_run_subprocess(script_path: Path, env: dict[str, str]):
    import subprocess
    try:
        return subprocess.run(
            [sys.executable, str(script_path)],
            cwd=str(VIDEO_DIR),
            env=env,
            capture_output=True,
            text=True,
            timeout=VIDEO_TIMEOUT,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"Video script exceeded {VIDEO_TIMEOUT} seconds") from exc


class BearerAuthMiddleware:
    """ASGI middleware protecting every MCP transport request."""

    def __init__(self, app: ASGIApp):
        self.app = app
        configured = os.getenv("MCP_SECRET_TOKEN")
        self.expected = configured.encode() if configured else None
        if self.expected is None:
            # Keep /health available so Render can complete its health check.
            # All MCP requests remain unauthorized until the operator adds a
            # real secret in Render; no fallback token is ever invented.
            logger.error("MCP_SECRET_TOKEN is not configured; /mcp is disabled")

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        path = scope.get("path", "")
        method = scope.get("method", "")
        # Claude Web has been observed to post to the host root even when the
        # connector URL includes /mcp. Support that exact POST shape as a
        # protected compatibility alias, while leaving every other root method
        # untouched.
        is_mcp_request = path.startswith("/mcp") or (path == "/" and method == "POST")
        if scope.get("type") == "http" and is_mcp_request:
            headers = dict(scope.get("headers", []))
            supplied = headers.get(b"authorization", b"")
            prefix = b"Bearer "
            valid = (
                self.expected is not None
                and supplied.startswith(prefix)
                and secrets.compare_digest(supplied[len(prefix):], self.expected)
            )
            if not valid:
                response = JSONResponse({"detail": "Unauthorized"}, status_code=401)
                await response(scope, receive, send)
                return
            if path == "/" and method == "POST":
                scope = dict(scope)
                scope["path"] = "/mcp"
        await self.app(scope, receive, send)


def health(_: Request) -> JSONResponse:
    return JSONResponse({"status": "ok", "service": APP_NAME})


def create_app() -> ASGIApp:
    # Keep the SDK-created lifespan: it initializes the Streamable HTTP task
    # group required for each MCP request. Mounting this app inside another
    # Starlette instance would otherwise drop that lifespan.
    streamable_app = mcp.streamable_http_app()
    streamable_app.routes.insert(0, Route("/health", health, methods=["GET"]))
    return BearerAuthMiddleware(streamable_app)


app = create_app()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
