"""Native Tonal data access; no separately managed Docker companion required.

Network calls are synchronous and must run through Home Assistant's executor.
Credentials are returned to the HA integration for config-entry persistence;
passwords are never saved. The upstream Tonal API is unofficial.
"""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import requests

from .summary_data import build_summary
from .tonal_data import (
    TonalAuthenticationError,
    apply_workout_titles,
    authenticate,
    build_activity_names,
    build_custom_workouts,
    download_workouts,
    fetch_workout_catalog,
    get_current_strength_scores,
    get_strength_score_history,
    get_user_info,
    get_user_profile,
    refresh_authentication,
)


class NativeAuthenticationRequired(Exception):
    """Tonal definitively rejected saved credentials, preserving rotated token state."""

    def __init__(self, message: str, tokens: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.tokens = tokens


class NativeConnectionError(Exception):
    """A network or transient service failure occurred after any token rotation."""

    def __init__(self, message: str, tokens: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.tokens = tokens


def authenticate_account(email: str, password: str) -> tuple[dict[str, Any], str]:
    """Exchange password for tokens and confirm stable Tonal account identity.

    Does not persist the password or retain it after this call.
    """
    try:
        tokens = authenticate(email, password)
        if not tokens.get("id_token"):
            raise NativeAuthenticationRequired("Tonal did not return an ID token")
        info = get_user_info(tokens["id_token"])
        user_id = str(info.get("id") or "")
        if not user_id:
            raise NativeConnectionError("Tonal user identity was not returned")
        return tokens, user_id
    except TonalAuthenticationError as exc:
        raise NativeAuthenticationRequired("Tonal rejected credentials") from exc
    except (ValueError, PermissionError) as exc:
        raise NativeAuthenticationRequired("Tonal rejected sign-in") from exc
    except requests.RequestException as exc:
        raise NativeConnectionError("Tonal sign-in network failure") from exc


def _refresh(tokens: dict[str, Any]) -> dict[str, Any]:
    """Return a complete token set, preserving a refresh token on nonrotation."""
    refresh_token = tokens.get("refresh_token")
    if not refresh_token:
        raise NativeAuthenticationRequired("No renewable Tonal token was issued")
    try:
        refreshed = refresh_authentication(refresh_token)
    except TonalAuthenticationError as exc:
        raise NativeAuthenticationRequired("Tonal rejected token renewal") from exc
    except (ConnectionError, requests.RequestException) as exc:
        raise NativeConnectionError("Tonal token renewal temporarily unavailable") from exc
    if not isinstance(refreshed, dict) or not refreshed.get("id_token"):
        raise NativeAuthenticationRequired("Tonal token renewal returned no ID token")
    return {**tokens, **refreshed, "refresh_token": refreshed.get("refresh_token") or refresh_token}


def _expires_soon(tokens: dict[str, Any]) -> bool:
    issued_at, expires_in = tokens.get("issued_at"), tokens.get("expires_in")
    if not isinstance(issued_at, (int, float)) or not isinstance(expires_in, (int, float)):
        return False
    return datetime.now(UTC).timestamp() + 120 >= issued_at + expires_in


def _get_summary(id_token: str, expected_user: str) -> dict[str, Any]:
    info = get_user_info(id_token)
    user_id = str(info.get("id") or "")
    if not user_id or user_id != expected_user:
        raise NativeAuthenticationRequired("Tonal account identity changed")
    profile = get_user_profile(id_token, user_id)
    workouts = download_workouts(id_token, user_id)
    catalog = fetch_workout_catalog(id_token, workouts)
    apply_workout_titles(workouts, catalog)
    workouts.sort(key=lambda x: x.get("beginTime", ""), reverse=True)
    summary = build_summary({
        "version": "3.0",
        "exportedAt": datetime.now(UTC).isoformat(),
        "user": info,
        "profile": profile,
        "workouts": workouts,
        "activityNames": build_activity_names(workouts),
        "workoutCatalog": catalog,
        "customWorkouts": build_custom_workouts(workouts, catalog),
        "strengthScoreHistory": get_strength_score_history(id_token, user_id),
        "currentStrengthScores": get_current_strength_scores(id_token, user_id),
    })
    return summary


def synchronize(tokens: dict[str, Any], expected_user: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """Fetch a summary and renew tokens without losing rotated refresh credentials.

    An exception carries any newly issued token set so HA can persist it even
    if the subsequent data fetch fails. A rejected user identity never changes
    which Tonal account is associated with the HA config entry.
    """
    if not tokens.get("id_token") or not expected_user:
        raise NativeAuthenticationRequired("No saved Tonal session")
    current = dict(tokens)
    rotated = False
    try:
        if _expires_soon(current) and current.get("refresh_token"):
            current = _refresh(current)
            rotated = True
        try:
            summary = _get_summary(current["id_token"], expected_user)
        except TonalAuthenticationError as exc:
            if rotated:
                raise NativeAuthenticationRequired(
                    "Tonal rejected renewed credentials", tokens=current
                ) from exc
            current = _refresh(current)
            rotated = True
            try:
                summary = _get_summary(current["id_token"], expected_user)
            except TonalAuthenticationError as again:
                raise NativeAuthenticationRequired(
                    "Tonal rejected renewed credentials", tokens=current
                ) from again
        return {
            "status": "ok",
            "auth_required": False,
            "auth_failures": 0,
            "last_sync": datetime.now(UTC).isoformat(),
            "last_error": None,
            "summary": summary,
        }, current
    except NativeAuthenticationRequired as exc:
        if rotated and exc.tokens is None:
            exc.tokens = current
        raise
    except (requests.RequestException, ConnectionError) as exc:
        raise NativeConnectionError(
            "Tonal service temporarily unreachable", tokens=current if rotated else None
        ) from exc
    except NativeConnectionError as exc:
        if rotated and exc.tokens is None:
            exc.tokens = current
        raise
    except Exception as exc:  # noqa: BLE001 - upstream parsing problems must not discard rotated tokens
        raise NativeConnectionError(
            "Tonal data synchronization failed", tokens=current if rotated else None
        ) from exc
