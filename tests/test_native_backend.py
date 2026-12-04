"""Contract tests for the no-SSH native ToneGet backend (no HA runtime required)."""
from __future__ import annotations

import importlib
import sys
import types
from pathlib import Path

import pytest


@pytest.fixture
def backend(monkeypatch):
    """Load the package's backend without requiring Home Assistant in CI."""
    name = "_toneget_native_test"
    module = types.ModuleType(name)
    module.__path__ = [str(Path(__file__).resolve().parents[1] / "custom_components" / "tonal_companion")]
    monkeypatch.setitem(sys.modules, name, module)
    for path in ("summary_data", "tonal_data", "native_backend"):
        sys.modules.pop(f"{name}.{path}", None)
    yield importlib.import_module(f"{name}.native_backend")
    for path in ("summary_data", "tonal_data", "native_backend"):
        sys.modules.pop(f"{name}.{path}", None)


def test_initial_sign_in_stores_tokens_not_password(backend, monkeypatch):
    monkeypatch.setattr(backend, "authenticate", lambda email, password: {
        "id_token": "id", "refresh_token": "refresh", "expires_in": 3600
    })
    monkeypatch.setattr(backend, "get_user_info", lambda token: {"id": "account-1"})
    tokens, user_id = backend.authenticate_account("person@example.org", "secret-password")
    assert user_id == "account-1"
    assert "password" not in tokens
    assert tokens["refresh_token"] == "refresh"


def test_refresh_rotation_retained_after_success(backend, monkeypatch):
    saved = {"id_token": "expired", "refresh_token": "old"}
    def get_data(token, expected):
        if token == "expired":
            raise backend.TonalAuthenticationError("expired")
        return {"profile": {"total_workouts": 2}}
    monkeypatch.setattr(backend, "_get_summary", get_data)
    monkeypatch.setattr(backend, "refresh_authentication", lambda token: {
        "id_token": "current", "refresh_token": "rotated", "expires_in": 3600
    })
    data, new = backend.synchronize(saved, "account-1")
    assert data["summary"]["profile"]["total_workouts"] == 2
    assert new["refresh_token"] == "rotated"
    assert saved["refresh_token"] == "old"


def test_refresh_rotation_retained_when_fetch_fails(backend, monkeypatch):
    saved = {"id_token": "expired", "refresh_token": "old"}
    monkeypatch.setattr(backend, "_get_summary", lambda token, expected: (
        (_ for _ in ()).throw(backend.TonalAuthenticationError("expired"))
        if token == "expired" else (_ for _ in ()).throw(ConnectionError("temporary failure"))
    ))
    monkeypatch.setattr(backend, "refresh_authentication", lambda _: {
        "id_token": "new", "refresh_token": "rotated"
    })
    with pytest.raises(backend.NativeConnectionError) as exc:
        backend.synchronize(saved, "account-1")
    assert exc.value.tokens["refresh_token"] == "rotated"


def test_network_failure_does_not_request_reauthentication(backend, monkeypatch):
    monkeypatch.setattr(backend, "_get_summary", lambda token, expected: (
        (_ for _ in ()).throw(ConnectionError("offline"))
    ))
    with pytest.raises(backend.NativeConnectionError) as exc:
        backend.synchronize({"id_token": "valid", "refresh_token": "still-valid"}, "account-1")
    assert exc.value.tokens is None


def test_missing_refresh_token_needs_login_only_after_token_rejection(backend, monkeypatch):
    monkeypatch.setattr(backend, "_get_summary", lambda token, expected: (
        (_ for _ in ()).throw(backend.TonalAuthenticationError("expired"))
    ))
    with pytest.raises(backend.NativeAuthenticationRequired):
        backend.synchronize({"id_token": "expired"}, "account-1")


def test_upstream_account_mismatch_is_rejected(backend, monkeypatch):
    monkeypatch.setattr(backend, "get_user_info", lambda _: {"id": "another-account"})
    with pytest.raises(backend.NativeAuthenticationRequired, match="identity"):
        backend._get_summary("token", "expected-account")


def test_on_demand_refresh_before_known_expiry(backend, monkeypatch):
    monkeypatch.setattr(backend, "_expires_soon", lambda _: True)
    monkeypatch.setattr(backend, "_get_summary", lambda token, expected: {"token": token})
    monkeypatch.setattr(backend, "refresh_authentication", lambda _: {"id_token": "fresh"})
    data, tokens = backend.synchronize({
        "id_token": "old", "refresh_token": "keep"
    }, "account-1")
    assert tokens["refresh_token"] == "keep"
    assert data["summary"]["token"] == "fresh"


def test_profile_auth_rejection_is_not_silently_ignored(backend, monkeypatch):
    class Rejected:
        status_code = 401

    monkeypatch.setattr(backend.get_user_profile.__globals__["requests"], "get", lambda *a, **k: Rejected())
    with pytest.raises(backend.TonalAuthenticationError):
        backend.get_user_profile("expired", "account-1")


def test_pagination_http_error_does_not_publish_partial_history(backend, monkeypatch):
    class Response:
        def __init__(self, status, total=None, batch=None):
            self.status_code = status
            self.headers = {"pg-total": str(total)} if total is not None else {}
            self.batch = batch

        def json(self):
            return self.batch

    responses = iter([
        Response(200, total=125),
        Response(200, batch=[{"id": f"workout-{i}"} for i in range(100)]),
        Response(503),
    ])
    monkeypatch.setattr(backend.download_workouts.__globals__["requests"], "get", lambda *a, **k: next(responses))
    with pytest.raises(ConnectionError, match="offset 100"):
        backend.download_workouts("session", "account-1")
