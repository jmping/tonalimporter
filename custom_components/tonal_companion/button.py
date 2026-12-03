"""Manual, authenticated ToneGet companion update button."""
from __future__ import annotations

import logging

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo, EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_MODE, CONF_UPDATER_TOKEN, CONF_UPDATER_URL, DOMAIN, MODE_NATIVE
from .updater import CompanionUpdateError, CompanionUpdater

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Only offer a button when a separate host updater is configured."""
    if entry.data.get(CONF_MODE) == MODE_NATIVE:
        return
    url = entry.options.get(CONF_UPDATER_URL)
    token = entry.options.get(CONF_UPDATER_TOKEN)
    if url and token:
        async_add_entities([ToneGetUpdateButton(hass, entry, CompanionUpdater(url, token))])


class ToneGetUpdateButton(ButtonEntity):
    """Ask the allowlisted host updater to refresh the ToneGet companion image."""

    _attr_has_entity_name = True
    _attr_name = "Update companion"
    _attr_icon = "mdi:package-up"
    _attr_entity_category = EntityCategory.CONFIG
    _attr_should_poll = False

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, client: CompanionUpdater) -> None:
        self._hass = hass
        self._client = client
        self._attr_unique_id = f"{entry.entry_id}_update_companion"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="ToneGet for Home Assistant",
            manufacturer="Community integration (unofficial)",
            model="ToneGet-derived Tonal data bridge",
        )

    async def async_press(self) -> None:
        """Trigger the narrowly scoped host operation, without Docker privileges."""
        try:
            result = await self._hass.async_add_executor_job(self._client.update)
        except CompanionUpdateError:
            _LOGGER.error("ToneGet companion update request failed; inspect host updater")
            return
        _LOGGER.info("ToneGet companion updater response: %s", result.get("state"))
