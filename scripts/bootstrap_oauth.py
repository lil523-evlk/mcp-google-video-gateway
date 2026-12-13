#!/usr/bin/env python3
"""Create ephemeral OAuth files from Render environment variables.

Only refresh tokens and client JSON are read from the environment. Generated
files live under /tmp and are never committed or persisted by the container.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

RUNTIME_DIR = Path(os.getenv("OAUTH_RUNTIME_DIR", "/tmp/mcp-oauth"))


def _write_json(env_name: str, target: Path) -> str | None:
    raw = os.getenv(env_name)
    if not raw:
        return None
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise SystemExit(f"{env_name} is not valid JSON: {exc}") from exc
    target.write_text(json.dumps(parsed), encoding="utf-8")
    target.chmod(0o600)
    return str(target)


def main() -> None:
    RUNTIME_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
    for env_name, filename in (
        ("YOUTUBE_CLIENT_SECRET_JSON", "youtube_client_secret.json"),
        ("GDRIVE_CLIENT_SECRET_JSON", "gdrive_client_secret.json"),
    ):
        _write_json(env_name, RUNTIME_DIR / filename)

    # Keep refresh tokens in environment variables. The application combines
    # them with client metadata at runtime rather than writing token files.
    print(f"OAuth runtime directory prepared at {RUNTIME_DIR}")


if __name__ == "__main__":
    main()
