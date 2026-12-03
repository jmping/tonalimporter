# Host-managed companion updates (Home Assistant Container)

The `host_updater.py` utility runs on the **trusted Docker host** alongside the ToneGet companion. It only operates on one allowlisted Compose service, and Home Assistant receives no access to the Docker socket or an SSH account.

**This is an optional advanced installation.** The initial deployment needs host-side setup; subsequent companion updates can be requested from Home Assistant's **Update companion** button. The button is not a HACS backend updater and does not install the host utility automatically.

## Preflight

- Python 3.12+ and the `docker compose` plugin are installed on the Docker host.
- Use the **GHCR Compose** deployment, with the `tonalimporter_data` named volume and the expected `tonalimporter` service/container names. If your current deployment is built from source, migrate deliberately and **preserve the existing token data volume** before changing deployment.
- Make a backup of the current token volume (sensitive; never commit it or paste its contents into issues).
- A secure host-to-Home Assistant-container route to the updater is available. The utility binds only to **127.0.0.1** by default. For Home Assistant running as another Docker container, configure an explicit, access-controlled local forward/proxy to loopback. **Do not publish port 8788 to the LAN or internet.** An HTTP proxy must not be public or share a broad untrusted network.

## Configure on the host

```sh
umask 077
mkdir -p ~/.config/toneget
python3 -c 'import secrets; print(secrets.token_urlsafe(48))' > ~/.config/toneget/updater-key
chmod 600 ~/.config/toneget/updater-key

# From your checked out tonalimporter directory:
export TONAL_UPDATER_KEY_FILE="$HOME/.config/toneget/updater-key"
export TONAL_UPDATER_COMPOSE="$PWD/docker-compose.ghcr.yml"
export TONAL_UPDATER_PROJECT_DIRECTORY="$PWD"
export TONAL_UPDATER_HOST=127.0.0.1
export TONAL_UPDATER_PORT=8788
python3 host_updater.py --check
python3 host_updater.py
```

For production use, manage the utility using your host's login-independent service scheduler (launchd on macOS or systemd on Linux), with explicit working directory, restricted environment and logs. The supplied code does not install or launch a privileged service automatically.

## Configure Home Assistant

Update the custom integration to a build containing updater support. Open **Settings → Devices & services → ToneGet → Configure** and enter:

- Updater URL: the private local URL forwarded to host updater port 8788.
- Updater token: contents of `~/.config/toneget/updater-key`.

After saving, the integration reloads and offers the **Update companion** button. Pressing it triggers a `docker compose pull tonalimporter` followed by `docker compose up -d --no-deps tonalimporter`. A persistent named volume retains token material.

## Security limits

The updater requires an authenticated Bearer token, stored in a private 0600 host file. Its only write operation is updating the allowlisted `tonalimporter` service from `ghcr.io/jmping/tonalimporter:<fixed-tag>`. It refuses Compose files containing multiple services, an unexpected container name, or build-based services. It never accepts a Docker command, target image, service name, path or shell text in the HTTP request. Use a host firewall or authenticated private proxy; the updater itself is **HTTP only**, so a remote network connection to it needs a secure tunnel.

**Important:** This initial version includes an update *button*, not a verified registry update check, rollback mechanism, release-policy manager, or automatic security-update service. It must not be exposed through Cloudflare, a public reverse proxy, or a remote URL.

To deactivate, clear the Home Assistant updater URL and stop the host-side service; HACS sensor data remains unaffected.
