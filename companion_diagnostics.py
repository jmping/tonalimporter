"""Companion service authentication diagnostics and version metadata.

This module intentionally exposes only non-secret token *presence*, not tokens.
"""
from __future__ import annotations

import os
from datetime import UTC, datetime
from typing import Any


def auth_diagnostics(tokens: dict[str, Any], state: dict[str, Any]) -> dict[str, Any]:
    """Return limited information safe for HA diagnostics."""
    token_expiry = None
    issued_at = tokens.get("issued_at")
    expires_in = tokens.get("expires_in")
    if isinstance(issued_at, (int, float)) and isinstance(expires_in, (int, float)):
        token_expiry = datetime.fromtimestamp(issued_at + expires_in, UTC).isoformat()
    return {
        "refresh_token_present": bool(tokens.get("refresh_token")),
        "id_token_present": bool(tokens.get("id_token")),
        "auth_failures": int(state.get("auth_failures", 0)),
        "auth_required": bool(state.get("auth_required", True)),
        "last_sync": state.get("last_sync"),
        "token_expiry": token_expiry,
        "companion_version": os.getenv("TONAL_COMPANION_VERSION", "development"),
    }
