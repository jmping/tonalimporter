"""ToneGet for Home Assistant, native or legacy companion-based mode."""
from __future__ import annotations

import logging
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import TonalApiError, TonalAuthRequired, TonalClient
from .const import (
    CONF_HOST,
    CONF_MODE,
    CONF_NATIVE_TOKENS,
    CONF_NATIVE_USER_ID,
    DOMAIN,
    MODE_NATIVE,
    PLATFORMS,
)
from .native_backend import (
    NativeAuthenticationRequired,
    NativeConnectionError,
    synchronize,
)

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Load sensors from native API or an existing companion installation."""
    native = entry.data.get(CONF_MODE) == MODE_NATIVE
    client = None if native else TonalClient(entry.data[CONF_HOST])

    def _persist_tokens(tokens):
        if tokens is not None and tokens != entry.data.get(CONF_NATIVE_TOKENS):
            hass.config_entries.async_update_entry(
                entry, data={**entry.data, CONF_NATIVE_TOKENS: tokens}
            )

    async def _async_update_data():
        if not native:
            try:
                return await hass.async_add_executor_job(client.summary)
            except TonalAuthRequired as err:
                raise ConfigEntryAuthFailed(str(err)) from err
            except TonalApiError as err:
                raise UpdateFailed(str(err)) from err

        try:
            data, tokens = await hass.async_add_executor_job(
                synchronize, dict(entry.data[CONF_NATIVE_TOKENS]), entry.data[CONF_NATIVE_USER_ID]
            )
        except NativeAuthenticationRequired as err:
            _persist_tokens(err.tokens)
            failures = int(entry.data.get("native_auth_failures", 0)) + 1
            hass.config_entries.async_update_entry(
                entry, data={**entry.data, "native_auth_failures": failures}
            )
            if failures >= 3:
                raise ConfigEntryAuthFailed("Tonal authentication must be renewed") from err
            raise UpdateFailed(f"Tonal authentication retry ({failures}/3)") from err
        except NativeConnectionError as err:
            _persist_tokens(err.tokens)
            raise UpdateFailed(str(err)) from err
        except Exception as err:  # noqa: BLE001 - unexpected upstream parsing failures are not credential revocation
            _LOGGER.warning("Tonal data synchronization failed: %s", type(err).__name__)
            raise UpdateFailed("Tonal data synchronization failed; retrying") from err
        else:
            if tokens != entry.data[CONF_NATIVE_TOKENS] or entry.data.get("native_auth_failures"):
                # Keep the latest refresh token and reset failure state.
                hass.config_entries.async_update_entry(
                    entry, data={**entry.data, CONF_NATIVE_TOKENS: tokens, "native_auth_failures": 0}
                )
            return data

    coordinator = DataUpdateCoordinator(
        hass, logger=_LOGGER, name="ToneGet for Home Assistant",
        update_method=_async_update_data,
        update_interval=timedelta(hours=3) if native else timedelta(minutes=15),
    )

    try:
        await coordinator.async_config_entry_first_refresh()
    except ConfigEntryAuthFailed:
        raise
    except Exception as err:  # noqa: BLE001
        raise ConfigEntryNotReady(str(err)) from err

    # Only legacy options need reload listeners. Native token rotations update
    # config-entry data frequently and must NOT cause a Home Assistant reload.
    if not native:
        entry.async_on_unload(entry.add_update_listener(async_update_options))
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload the shared platforms and coordinator."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return unloaded


async def async_update_options(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload on option changes."""
    await hass.config_entries.async_reload(entry.entry_id)
