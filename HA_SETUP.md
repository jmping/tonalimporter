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

## Legacy companion setup

For users deliberately retaining the existing separate Docker companion, the previous setup instructions remain in [docs/legacy-companion.md](docs/legacy-companion.md). This does not affect native installations. HACS updates only the integration for the legacy mode, whereas native mode contains the complete data-collection code.
