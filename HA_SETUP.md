# ToneGet installation and migration

## Recommended: no-SSH, HACS-native installation

> **Experimental branch status:** This new setup is not yet available in a tagged release. Follow these directions when a native-mode release is published.

1. Add `https://github.com/jmping/tonalimporter` to HACS as a custom integration repository.
2. Install **ToneGet for Home Assistant** and restart Home Assistant.
3. Under **Settings → Devices & services → Add integration**, select **ToneGet for Home Assistant**.
4. Enter your Tonal account email and password in Home Assistant.
5. The integration authenticates with Tonal and populates sensors; no SSH, Docker Compose, second container, host service or port configuration is needed.
6. In future, use HACS to update both the integration and bundled Tonal API/synchronization code.

The Tonal password is used for the sign-in exchange only; tokens returned by Tonal are retained in Home Assistant's config-entry storage, which is accessible to HA administrators and included in backups. Treat backups as sensitive. ToneGet does not encrypt the tokens and does not provide a cloud proxy. The unofficial upstream API might change.

### Migrate from a companion-based installation

Do not remove the old config entry first. Instead:

1. Upgrade the Home Assistant component to a native-capable release through HACS.
2. Open **Settings → Devices & services → ToneGet → Configure**.
3. Leave **Switch to native mode** selected and sign into Tonal on the following screen.
4. The same config-entry ID is retained, preserving sensor unique IDs and dashboard references. Confirm your sensors work before decommissioning the Docker companion.
5. Retain/backup the old token volume before deleting anything. This migration does **not** automatically stop or uninstall the old container.

Companion-based configurations remain supported for installations that prefer them. Their separate Docker service is still upgraded independently. The legacy host-updater UI is not required in native mode.

### Authentication behavior

Native mode attempts to renew saved tokens when their known expiry approaches or Tonal rejects a token. If Tonal issues rotated refresh tokens, the integration persists replacements to the HA config entry. A transient network or data-download failure does not trigger reauthentication. Repeated confirmed credential rejection can trigger a native HA reauthentication dialog, without needing to repeat Docker setup.

Whether Tonal issues refresh tokens and how long they remain valid are outside this project's control. If periodic re-login persists, check whether a renewable refresh token was issued; do not paste credential material into issues.

## Legacy companion setup (existing installations)

The procedures below apply **only** if you deliberately use the older separate companion architecture; they are not part of the recommended new installation.

## 1. Start the companion service

```bash
cp docker-compose.example.yml docker-compose.yml
docker compose up -d --build
```

No Tonal password is stored in the Compose file.

Optional environment settings include:

```env
TONAL_SYNC_INTERVAL_MINUTES=180
TONAL_AUTH_FAILURE_THRESHOLD=3
```

Check the service locally:

```bash
curl http://127.0.0.1:8787/health
```

Before initial authentication, `auth_required` is expected.

## 2. Make the service reachable from Home Assistant

If Home Assistant runs in Docker, `127.0.0.1` inside the Home Assistant container refers to the Home Assistant container itself, not the Docker host.

Preferred setup: place Home Assistant and `tonalimporter` on the same private Docker network and configure the integration with:

```text
http://tonalimporter:8787
```

Depending on the Docker host, this may also work:

```text
http://host.docker.internal:8787
```

Use the URL that is actually reachable from the Home Assistant container. Do not change a working companion URL unnecessarily.

Keep port 8787 private. Do not expose the companion service directly to the public internet, Cloudflare, or public SSH.

## 3. Install the Home Assistant integration

### HACS

Add this repository to HACS as a custom repository with category **Integration**:

```text
https://github.com/jmping/tonalimporter
```

Install **ToneGet for Home Assistant**, then restart Home Assistant.

### Manual installation

Copy:

```text
custom_components/tonal_companion/
```

to:

```text
/config/custom_components/tonal_companion/
```

and restart Home Assistant.

## 4. Add the integration

1. Go to **Settings > Devices & services > Add Integration**.
2. Search for **ToneGet for Home Assistant**.
3. Enter the private companion-service URL.
4. If authentication is required, Home Assistant will surface its reauthentication flow.
5. Enter the Tonal account email and password in Home Assistant.
6. After successful authentication, Home Assistant reloads the integration and creates sensors.

The config entry stores only the local companion URL, not the Tonal password.

## Reauthentication and recovery

The integration uses Home Assistant's native config-entry reauthentication mechanism.

The companion attempts token refresh and sync recovery before requiring user action. After repeated confirmed authentication failures, it reports `auth_required`; Home Assistant then raises `ConfigEntryAuthFailed` and surfaces a reauthentication prompt.

A reauthentication prompt does not necessarily mean the old token material has been deleted. The companion can continue retrying saved credentials, and a later successful sync clears the failure counter and auth-required state.

## Update behavior

There are two update paths:

- **Home Assistant integration:** update through HACS when a new repository release is available.
- **Companion service:** update the local Git checkout and rebuild/restart the Docker service when companion code changes.

For a Docker Compose deployment:

```bash
git pull --ff-only origin main
docker compose up -d --build
```

Review release notes before upgrading because some releases may change only the HA component while others also change the companion.

## Sensors

Enabled by default:

- Strength Score
- Upper Strength Score
- Lower Strength Score
- Core Strength Score
- Workouts 7d
- Workouts 30d
- Volume 7d
- Volume 30d
- Total Workouts
- Latest Workout

Many additional lifetime, rolling-window, latest-workout, record, strength-region, muscle, recent-workout, and diagnostic entities are created disabled by default.

## Security notes

- Keep the companion API on a trusted private network.
- Treat `/data/tonal_token.json` as sensitive.
- Do not expose port 8787 publicly.
- Protect Home Assistant backups and recorder data because workout information may be sensitive.
- The project uses an unofficial Tonal API/authentication workflow and can break if Tonal changes its service.

## Troubleshooting

### Companion is unreachable

Check that the companion container is running, that `/health` responds from an appropriate trusted host, and that the configured URL is reachable **from inside the Home Assistant container**. `127.0.0.1` in one container does not refer to another container or the Docker host.

### Reauthentication prompt

The companion requests reauthentication only after repeated confirmed authentication failures (three by default). A temporary upstream/network error should not discard stored credentials. When a valid refresh token is available, the companion attempts refresh and retries sync. A later successful sync clears any outstanding `auth_required` state. If the refresh token has expired or been revoked, sign in again from the Home Assistant integration UI.

### Checking token persistence safely

The companion stores returned token material in its private data volume. To verify whether a refresh token exists, inspect the JSON **keys/presence only**; never print actual token strings or attach the token file to a bug report. A long-lived session cannot be guaranteed: Tonal/Auth0 controls whether refresh tokens are returned, their lifetimes, rotation, and revocation.

### Upgrade after authentication changes

HACS does not update `tonal_service.py`. Pull the matching release/branch and rebuild the companion Docker service, then upgrade the Home Assistant component through HACS when a compatible release is available. Keep the token data volume when recreating the container.

## Diagnosing repeated sign-in prompts (companion versions with diagnostics)

The companion exposes `GET /diagnostics` on its **private** local port. It returns only presence flags for saved ID/refresh tokens, consecutive auth failures, last successful synchronization, an estimated token expiry when known, and a companion version string; it never returns token values.

From the Docker host run `curl -s http://127.0.0.1:8787/diagnostics`. If `refresh_token_present` is false, the upstream Auth0 exchange did not issue a refresh token (or the saved token file predates refresh support). If true and reauthentication continues, inspect companion logs for refresh rejection and confirm the service uses the current container image and persistent `tonalimporter_data` volume. A successful test under a real Tonal account is required to confirm upstream behavior.

**Important:** HACS only updates the HA integration; it cannot update the separate companion image. Reinstalling the HA integration alone will not change the service's token-refresh logic. Do not print tokens or share the token file.

## Updating the companion from the Home Assistant UI

On Home Assistant OS/Supervised, a properly packaged Home Assistant add-on/app can expose an update button and handle companion image upgrades inside the UI. The current Docker Compose companion is **not** such an add-on. On Home Assistant Container (including a Mac-hosted Docker installation), Home Assistant does not manage unrelated Docker images/containers or their privileged Docker socket. Therefore an HA-integrated backend updater would require an additional authenticated local update agent or a Docker management service, carrying substantially greater privilege and security risk than the existing read-only integration.

For the current deployment, prefer a pinned GHCR image plus a trusted host-side updater/Watchtower-like service, or a narrowly scoped host-side scheduler that pulls and recreates **only** the companion. Keep `tonalimporter_data` intact so saved tokens survive replacement. Do not expose a generic command-execution or Docker-socket endpoint to Home Assistant or the internet. Backend image auto-update and HA UI buttons have not been implemented by this diagnostic change.
