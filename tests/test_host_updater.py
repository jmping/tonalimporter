"""Host updater safety tests; no real Docker daemon required."""
import json
from pathlib import Path

import pytest

import host_updater


def test_rejects_non_allowlisted_image(monkeypatch):
    monkeypatch.setattr(host_updater, "TARGET_IMAGE", "ghcr.io/attacker/package")
    with pytest.raises(RuntimeError, match="allow"):
        host_updater._validate_ref()


def test_rejects_compose_with_other_services(monkeypatch):
    conf = {"services": {
        "tonalimporter": {"image": "ghcr.io/jmping/tonalimporter:edge", "container_name": "tonalimporter"},
        "unrelated": {"image": "busybox:latest"},
    }}
    monkeypatch.setattr(host_updater, "compose", lambda *a: json.dumps(conf))
    with pytest.raises(RuntimeError, match="allowlisted"):
        host_updater._configured_image()


def test_rejects_build_based_compose(monkeypatch):
    conf = {"services": {"tonalimporter": {"image": "ghcr.io/jmping/tonalimporter:edge",
        "container_name": "tonalimporter", "build": {"context": "."}}}}
    monkeypatch.setattr(host_updater, "compose", lambda *a: json.dumps(conf))
    with pytest.raises(RuntimeError, match="allowlisted"):
        host_updater._configured_image()


def test_accepts_single_allowlisted_service(monkeypatch):
    conf = {"services": {"tonalimporter": {"image": "ghcr.io/jmping/tonalimporter:edge",
        "container_name": "tonalimporter"}}}
    monkeypatch.setattr(host_updater, "compose", lambda *a: json.dumps(conf))
    assert host_updater._configured_image() == "ghcr.io/jmping/tonalimporter:edge"


def test_requires_restrictive_secret_file(monkeypatch, tmp_path: Path):
    secret = tmp_path / "key"
    secret.write_text("A" * 48)
    secret.chmod(0o644)
    monkeypatch.setenv("TONAL_UPDATER_KEY_FILE", str(secret))
    with pytest.raises(RuntimeError, match="0600"):
        host_updater._api_key()
    secret.chmod(0o600)
    assert host_updater._api_key() == "A" * 48


def test_begin_update_rejects_concurrent_requests(monkeypatch):
    monkeypatch.setattr(host_updater, "perform_update", lambda: None)
    assert host_updater.UPDATE_LOCK.acquire(blocking=False)
    try:
        assert host_updater.begin_update() is False
    finally:
        host_updater.UPDATE_LOCK.release()
