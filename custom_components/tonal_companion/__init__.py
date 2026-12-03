"""ToneGet for Home Assistant integration."""

from __future__ import annotations

from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import TonalApiError, TonalAuthRequired, TonalClient
from .const import CONF_HOST, DOMAIN, PLATFORMS


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up ToneGet from a config entry."""
    client = TonalClient(entry.data[CONF_HOST])

    async def _async_update_data():
        try:
            return await hass.async_add_executor_job(client.summary)
        except TonalAuthRequired as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except TonalApiError as err:
            raise UpdateFailed(str(err)) from err

    entry.async_on_unload(entry.add_update_listener(async_update_options))

    coordinator = DataUpdateCoordinator(
        hass,
        logger=__import__("logging").getLogger(__name__),
        name="ToneGet for Home Assistant",
        update_method=_async_update_data,
        update_interval=timedelta(minutes=15),
    )

    try:
        await coordinator.async_config_entry_first_refresh()
    except ConfigEntryAuthFailed:
        raise
    except Exception as err:  # noqa: BLE001
        raise ConfigEntryNotReady(str(err)) from err

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a ToneGet config entry."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return unloaded


async def async_update_options(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload platforms when host-updater credentials are configured."""
    await hass.config_entries.async_reload(entry.entry_id)
