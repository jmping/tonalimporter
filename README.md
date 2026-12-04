# ToneGet for Home Assistant

<p align="center"><img src="handle.jpg" alt="Generic strength-training handle artwork" width="320"></p>

**Your Tonal workout data in Home Assistant — no Docker companion, SSH, command line, or separate backend installation required.**

<p align="center">
  <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=jmping&repository=tonalimporter&category=integration"><img src="https://my.home-assistant.io/badges/hacs_repository.svg" alt="Install ToneGet through HACS"></a>
  &nbsp;
  <a href="https://my.home-assistant.io/redirect/config_flow_start/?domain=tonal_companion"><img src="https://my.home-assistant.io/badges/config_flow_start.svg" alt="Add ToneGet in Home Assistant"></a>
</p>

> **0.4.0 beta test:** The native, no-companion integration has passed automated checks, but has not yet been verified with a live Tonal account or a production Home Assistant instance. If you are upgrading an existing installation, keep the legacy companion running until native mode has successfully synchronized and preserve a backup of its data volume.

## Quick start (native mode; 0.4.0 beta)

1. In Home Assistant, open HACS and add `https://github.com/jmping/tonalimporter` as a **custom integration repository** if it is not already listed.
2. Install **ToneGet for Home Assistant**, then restart Home Assistant as HACS instructs.
3. Go to **Settings → Devices & services → Add integration → ToneGet for Home Assistant**.
4. Enter your **Tonal email and password once**. The integration exchanges these credentials directly with Tonal over HTTPS, then stores session-token material in Home Assistant's config-entry storage. Your password is not persisted.
5. Your workout and strength sensors appear directly in Home Assistant. Updates to both the integration and its bundled data-collection code arrive via HACS; there is no companion image to update.

**Privacy:** Tonal tokens are sensitive and are stored in Home Assistant's configuration storage/backups, which are not encrypted by ToneGet. Secure your HA instance and backups. No developer-hosted cloud relay or telemetry is used. Refresh-token availability and expiry are controlled by Tonal; repeated sign-in can still be required if Tonal does not issue or honor renewable credentials.

### Existing companion-based installations

Home Assistant **Settings → Devices & services → ToneGet → Configure → Switch to native mode**. Sign into Tonal. The same HA config entry is reused, so its existing entity unique IDs and dashboard references remain intact. Keep the old Docker companion running until native-mode syncing is verified, then you can retire it separately. Never delete the old companion token volume as part of migration without a backup. Migration is voluntary; existing companion installations are supported.

## How it works

```text
Home Assistant UI
     ↓  (one-time account sign-in)
ToneGet custom integration installed via HACS
     ↓  (HTTPS, scheduled data fetch and token refresh)
Tonal (unofficial API)
     ↓
Home Assistant entities and history
```

All client and aggregation code runs inside Home Assistant. The original command-line exporter and legacy companion remain in the repository for existing installations, but they are **not needed** for new native-mode setups.

> **Unofficial:** Not affiliated with or endorsed by Tonal Systems, Inc. The integration is community-built, developed with AI assistance, and relies on an undocumented upstream API that may change without notice.

## Home Assistant entities

Enabled by default:

- Strength Score
- Upper Strength Score
- Lower Strength Score
- Core Strength Score
- Workouts over 7 days
- Workouts over 30 days
- Volume over 7 days
- Volume over 30 days
- Total workouts
- Latest workout

Additional entities are created disabled by default and can be enabled from Home Assistant's entity registry. Depending on what Tonal returns for the account, these include:

- Lifetime volume, reps, sets, first workout, and days since last workout
- Latest workout volume, reps, sets, duration, type, movement count, max weight, estimated 1RM, ROM, and power where available
- 14/90/365-day workout and volume windows
- 7/30-day rep totals and average workout volume
- Best-observed workout volume, workout reps, set weight, 1RM, ROM, and power from downloaded history
- A recent-workouts entity with the ten most recent workout summaries as attributes
- Workout-type counts
- Strength Score history
- Strength Score regions and individual muscle Strength Scores returned by the API
- Service diagnostics such as last sync and service status

Some metrics depend on fields returned by Tonal and may be unavailable for older workouts or specific workout types. Record-style metrics are best values observed in the data returned to ToneGet; they are not claimed to be official Tonal PR records.

## ToneGet exporter

The original ToneGet command-line exporter remains available:

```bash
python3 -m pip install -r requirements.txt
python3 sync_workouts.py
```

It can export workout history, sets/reps/weights/volume, Strength Score data, custom workout metadata, and other workout metrics to JSON.

## Upstream attribution

This project is derived from the ToneGet project originally published at:

- https://github.com/curlrequests/toneget

The ToneGet exporter code and this fork are distributed under the MIT License. See [LICENSE](LICENSE) for the license text and [DISCLAIMER.md](DISCLAIMER.md) for supplemental project guidance.

## Terms and service risk

This project relies on an unofficial authentication/API workflow. Tonal may change its API or authentication behavior at any time, and automated access may be restricted by Tonal's terms or technical controls. Use this software at your own risk and only with accounts/data you are authorized to access.

This project does not attempt to download or redistribute Tonal instructional videos, coaching content, or other proprietary service content.

## Development status

The Home Assistant integration is currently **beta software**. It is a community-built, vibecoded bridge rather than an official Tonal or Home Assistant product. Before filing an issue, update to the latest release/branch and reproduce the problem. Do not post passwords, tokens, full exported workout files, or other sensitive personal data in issues.

## License

MIT License. See [LICENSE](LICENSE).
