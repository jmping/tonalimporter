"""Exercise token metadata while keeping refresh credentials private."""
from unittest.mock import Mock, patch

from sync_workouts import authenticate, refresh_authentication


def test_refresh_records_issued_at_without_modifying_refresh_token():
    response = Mock(status_code=200)
    response.json.return_value = {"id_token": "new-id", "refresh_token": "new-refresh", "expires_in": 3600}
    with patch("sync_workouts.requests.post", return_value=response), patch("sync_workouts.time.time", return_value=1000):
        tokens = refresh_authentication("old-refresh")
    assert tokens["issued_at"] == 1000
    assert tokens["refresh_token"] == "new-refresh"


def test_login_records_issued_at():
    response = Mock(status_code=200)
    response.json.return_value = {"id_token": "new-id", "expires_in": 3600}
    with patch("sync_workouts.requests.post", return_value=response), patch("sync_workouts.time.time", return_value=2000):
        tokens = authenticate("test@example.com", "not-real-password")
    assert tokens["issued_at"] == 2000
