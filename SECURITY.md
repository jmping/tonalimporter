# Security Policy

## Project status

ToneGet for Home Assistant is an unofficial community project, not affiliated with Tonal Systems, Inc. The data API and authentication workflow are unofficial and can change without notice.

## Recommended native integration

New HACS installations communicate **directly from the Home Assistant process to Tonal over HTTPS**; they do not run a separate Docker companion, privileged updater, network port, or hosted developer relay.

During initial sign-in and reauthentication, Home Assistant accepts the Tonal email and password. These are used for an authentication exchange only. The password is not persisted by ToneGet.

**Tonal session tokens, including any refresh token issued upstream, are saved inside Home Assistant's config-entry storage** so the integration can operate without repeated passwords. Home Assistant config entries are **not encrypted by ToneGet**. Administrators who can access Home Assistant's configuration files and unencrypted backups may be able to read these tokens. Secure your Home Assistant host, backups, and account accordingly.

The integration attempts token refresh and persists rotated credentials. Temporary network errors or upstream parsing failures should not erase saved tokens or force a login. Tonal ultimately controls whether refresh tokens are issued, their expiration, and revocation.

Workout data is retrieved from Tonal and processed within Home Assistant. Sensors and recorder history may contain personal fitness information; protect associated backups.

## Existing companion deployments (optional legacy mode)

Older installations retain their original architecture: Home Assistant contacts a separate local Docker companion. These users should continue to protect the unauthenticated companion HTTP API and keep it on a trusted private Docker network or loopback. **Do not expose companion port 8787 to the internet.**

The legacy companion stores Tonal token material in its Docker data volume (file permissions 0600). It does not persist the Tonal password. Existing users can migrate from the Home Assistant integration's Configure flow without deleting the HA config entry; keep a secure copy of the companion volume until verified.

The standalone `sync_workouts.py` exporter still authenticates interactively and can create sensitive workout exports.

## Privacy and reporting

There is no ToneGet-hosted cloud relay, project telemetry, tracking pixel, or analytics backend. Tonal receives requests required to access your account.

**Never post passwords, session tokens, full workout exports, or private Home Assistant configuration files in public issues.** For security-sensitive reports contact the repository maintainer privately through the method listed on their GitHub profile. Describe the affected version, reproduction steps, and impact without providing actual credentials.

## User checklist

- Use a unique Tonal password and protect your Home Assistant admin access.
- Secure Home Assistant config entries and backups; native tokens are stored there.
- Install updates through HACS and keep Home Assistant itself patched.
- Do not publish raw workout data or tokens to GitHub issue trackers.
- For legacy deployments, keep the companion API private and its Docker token volume protected.
