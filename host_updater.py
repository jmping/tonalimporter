"""Allowlisted, host-managed ToneGet companion updater.

Run on the trusted Docker host, never inside Home Assistant. Does not offer
arbitrary command execution or unrestricted Docker API access.
"""
from __future__ import annotations

import argparse
import hmac
import json
import logging
import os
import subprocess
import threading
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

LOG = logging.getLogger("tonal_updater")
HOST = os.environ.get("TONAL_UPDATER_HOST", "127.0.0.1")
PORT = int(os.environ.get("TONAL_UPDATER_PORT", "8788"))
COMPOSE = Path(os.environ.get("TONAL_UPDATER_COMPOSE", "docker-compose.ghcr.yml")).resolve()
PROJECT_DIRECTORY = Path(os.environ.get("TONAL_UPDATER_PROJECT_DIRECTORY", str(COMPOSE.parent))).resolve()
TARGET_IMAGE = os.environ.get("TONAL_UPDATER_IMAGE", "ghcr.io/jmping/tonalimporter")
TAG = os.environ.get("TONAL_UPDATER_TAG", "edge")
SERVICE = "tonalimporter"
UPDATE_LOCK = threading.Lock()
STATE_LOCK = threading.Lock()
STATE: dict[str, Any] = {"state": "idle", "last_attempt": None, "last_success": None, "last_error": None}


def _validate_ref() -> None:
    """Prevent caller-controlled image/repository target substitution."""
    if TARGET_IMAGE != "ghcr.io/jmping/tonalimporter":
        raise RuntimeError("Only the official configured ToneGet companion image is allowed")
    if not TAG or not all(c.isalnum() or c in "._-" for c in TAG):
        raise RuntimeError("Invalid fixed companion image tag")


def _api_key() -> str:
    """Load authentication secret from a file rather than command arguments."""
    path = os.environ.get("TONAL_UPDATER_KEY_FILE")
    if not path:
        raise RuntimeError("TONAL_UPDATER_KEY_FILE is required")
    secret_file = Path(path).resolve()
    if secret_file.stat().st_mode & 0o077:
        raise RuntimeError("Updater key file must have permissions 0600")
    token = secret_file.read_text(encoding="utf-8").strip()
    if len(token) < 32:
        raise RuntimeError("Updater token must contain at least 32 characters")
    return token


def docker(*args: str) -> str:
    """Invoke Docker with fixed subcommands and no shell interpolation."""
    proc = subprocess.run(["docker", *args], capture_output=True, text=True, timeout=240, check=False)
    if proc.returncode:
        # Docker errors can include image references or daemon metadata.
        LOG.error("Docker operation failed (exit %d)", proc.returncode)
        raise RuntimeError("Docker update operation failed")
    return proc.stdout.strip()


def compose(*args: str) -> str:
    return docker("compose", "--project-directory", str(PROJECT_DIRECTORY), "-f", str(COMPOSE), *args)


def _image_ref() -> str:
    return f"{TARGET_IMAGE}:{TAG}"


def _configured_image() -> str:
    """Verify the allowlisted service image before running any update."""
    _validate_ref()
    services = json.loads(compose("config", "--format", "json")).get("services", {})
    item = services.get(SERVICE) or {}
    image = item.get("image")
    if len(services) != 1 or image != _image_ref() or "build" in item:
        raise RuntimeError("Compose must use the configured pinned/allowlisted ToneGet image")
    container_name = item.get("container_name")
    if container_name != SERVICE:
        raise RuntimeError("Updater expects the dedicated ToneGet container name")
    if item.get("privileged") or item.get("network_mode") == "host":
        raise RuntimeError("Unsafe container privileges/network are not supported")
    return image


def _current_container_image() -> str | None:
    """Read image ID of the existing service without mutating Docker state."""
    ids = compose("ps", "-q", SERVICE).splitlines()
    if len(ids) != 1:
        return None
    value = docker("inspect", "--type", "container", "--format", "{{.Image}}", ids[0])
    return value or None


def _available_image_id() -> str | None:
    try:
        return docker("image", "inspect", "--format", "{{.Id}}", _image_ref())
    except RuntimeError:
        return None


def status() -> dict[str, Any]:
    with STATE_LOCK:
        data = dict(STATE)
    try:
        _configured_image()
        current_id = _current_container_image()
        available_id = _available_image_id()
        data["installed_image_id"] = current_id
        data["cached_image_id"] = available_id
        data["cached_update_available"] = bool(current_id and available_id and current_id != available_id)
    except Exception:  # noqa: BLE001 - diagnostic status is best-effort
        data["status_error"] = "Unable to inspect the companion"
    return {"updater": data, "target_image": _image_ref(), "updates_managed_by": "host"}


def perform_update() -> None:
    """Update only the allowlisted Compose service, asynchronously for HA clients."""
    try:
        _configured_image()
        compose("pull", SERVICE)
        compose("up", "-d", "--no-deps", SERVICE)
        # Verify a companion is alive; do not expose other containers' state.
        running = compose("ps", "--status", "running", "--services")
        if SERVICE not in running.splitlines():
            raise RuntimeError("Companion is not running following update")
    except Exception:  # noqa: BLE001 - isolate updater thread and retain failure status
        LOG.exception("ToneGet companion update failed")
        with STATE_LOCK:
            STATE["state"] = "failed"
            STATE["last_error"] = "Update failed; inspect host service logs"
    else:
        with STATE_LOCK:
            STATE["state"] = "idle"
            STATE["last_success"] = datetime.now(UTC).isoformat()
            STATE["last_error"] = None
    finally:
        UPDATE_LOCK.release()


def begin_update() -> bool:
    if not UPDATE_LOCK.acquire(blocking=False):
        return False
    with STATE_LOCK:
        STATE["state"] = "updating"
        STATE["last_attempt"] = datetime.now(UTC).isoformat()
        STATE["last_error"] = None
    threading.Thread(target=perform_update, name="toneget-update", daemon=True).start()
    return True


class Handler(BaseHTTPRequestHandler):
    """Strict loopback HTTP endpoint; access must be authenticated."""

    def _authorized(self) -> bool:
        supplied = self.headers.get("Authorization", "")
        return hmac.compare_digest(supplied, "Bearer " + self.server.api_key)

    def _respond(self, code: int, payload: dict[str, Any]) -> None:
        raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:
        if not self._authorized():
            self._respond(401, {"error": "unauthorized"})
        elif self.path == "/status":
            self._respond(200, status())
        else:
            self._respond(404, {"error": "not_found"})

    def do_POST(self) -> None:
        if not self._authorized():
            self._respond(401, {"error": "unauthorized"})
        elif self.path == "/update":
            if self.headers.get("Content-Length", "0") not in ("", "0"):
                self._respond(400, {"error": "request_body_not_allowed"})
                return
            if begin_update():
                self._respond(202, {"state": "updating"})
            else:
                self._respond(409, {"state": "already_updating"})
        else:
            self._respond(404, {"error": "not_found"})

    def log_message(self, format: str, *args: Any) -> None:
        LOG.info("%s %s", self.address_string(), format % args)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="Validate allowlist and configuration, do not start HTTP")
    args = parser.parse_args()
    if HOST not in {"127.0.0.1", "::1"}:
        raise RuntimeError("Updater must bind to loopback only")
    _api_key()
    _validate_ref()
    _configured_image()
    if args.check:
        print("Updater configuration valid")
        return
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    server.api_key = _api_key()
    LOG.info("ToneGet updater listening on loopback %s:%s", HOST, PORT)
    server.serve_forever()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
