"""Credential diagnostics disclose only metadata, never secrets."""
from companion_diagnostics import auth_diagnostics


def test_auth_diagnostics_redacts_credential_values(monkeypatch):
    monkeypatch.setenv("TONAL_COMPANION_VERSION", "test")
    tokens = {"id_token": "secret-ID", "refresh_token": "secret-REFRESH", "issued_at": 1000, "expires_in": 3600}
    state = {"auth_failures": 2, "auth_required": False, "last_sync": "2026-12-03T00:00:00+00:00"}
    result = auth_diagnostics(tokens, state)
    assert result["refresh_token_present"] is True
    assert result["auth_failures"] == 2
    assert result["companion_version"] == "test"
    assert result["token_expiry"] == "1970-01-01T01:16:40+00:00"
    assert "secret-ID" not in repr(result)
    assert "secret-REFRESH" not in repr(result)


def test_auth_diagnostics_handles_missing_fields():
    result = auth_diagnostics({}, {})
    assert result["refresh_token_present"] is False
    assert result["id_token_present"] is False
    assert result["token_expiry"] is None
    assert result["auth_required"] is True
