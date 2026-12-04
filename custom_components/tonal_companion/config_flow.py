"""Configuration for ToneGet: native no-companion mode by default."""
from __future__ import annotations

from typing import Any, Mapping

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import TonalApiError, TonalClient
from .const import (
    CONF_HOST,
    CONF_MIGRATE,
    CONF_MODE,
    CONF_NATIVE_TOKENS,
    CONF_NATIVE_USER_ID,
    DEFAULT_HOST,
    DOMAIN,
    MODE_NATIVE,
)
from .native_backend import (
    NativeAuthenticationRequired,
    NativeConnectionError,
    authenticate_account,
)


def _credentials_schema() -> vol.Schema:
    return vol.Schema({
        vol.Required(CONF_EMAIL): TextSelector(
            TextSelectorConfig(type=TextSelectorType.EMAIL, autocomplete="username")
        ),
        vol.Required(CONF_PASSWORD): TextSelector(
            TextSelectorConfig(type=TextSelectorType.PASSWORD, autocomplete="current-password")
        ),
    })


class TonalCompanionConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Native HACS configuration with preserved companion reauthentication."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: config_entries.ConfigEntry) -> config_entries.OptionsFlow:
        return ToneGetOptionsFlow()

    def __init__(self) -> None:
        self._host = DEFAULT_HOST

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Set up without Docker or a separately installed backend."""
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                tokens, user_id = await self.hass.async_add_executor_job(
                    authenticate_account, user_input[CONF_EMAIL], user_input[CONF_PASSWORD]
                )
            except NativeAuthenticationRequired:
                errors["base"] = "invalid_auth"
            except NativeConnectionError:
                errors["base"] = "cannot_connect"
            except Exception:  # noqa: BLE001 - unexpected upstream response must not leak secrets
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(f"tonal_{user_id}")
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title="ToneGet for Home Assistant",
                    data={
                        CONF_MODE: MODE_NATIVE,
                        CONF_NATIVE_USER_ID: user_id,
                        CONF_NATIVE_TOKENS: tokens,
                    },
                )
        return self.async_show_form(
            step_id="user", data_schema=_credentials_schema(), errors=errors
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> FlowResult:
        """Recover from upstream rejection with the existing HA entry ID."""
        self._entry = self._get_reauth_entry()
        self._host = entry_data.get(CONF_HOST, DEFAULT_HOST)
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            if self._entry.data.get(CONF_MODE) == MODE_NATIVE:
                try:
                    tokens, user_id = await self.hass.async_add_executor_job(
                        authenticate_account, user_input[CONF_EMAIL], user_input[CONF_PASSWORD]
                    )
                except NativeAuthenticationRequired:
                    errors["base"] = "invalid_auth"
                except NativeConnectionError:
                    errors["base"] = "cannot_connect"
                except Exception:  # noqa: BLE001
                    errors["base"] = "cannot_connect"
                else:
                    if user_id != self._entry.data.get(CONF_NATIVE_USER_ID):
                        errors["base"] = "wrong_account"
                    else:
                        return self.async_update_reload_and_abort(
                            self._entry, data_updates={CONF_NATIVE_TOKENS: tokens}
                        )
            else:
                client = TonalClient(self._host)
                try:
                    await self.hass.async_add_executor_job(
                        client.authenticate, user_input[CONF_EMAIL], user_input[CONF_PASSWORD]
                    )
                except TonalApiError:
                    errors["base"] = "invalid_auth"
                else:
                    return self.async_update_reload_and_abort(self._entry)

        return self.async_show_form(
            step_id="reauth_confirm", data_schema=_credentials_schema(), errors=errors
        )


class ToneGetOptionsFlow(config_entries.OptionsFlowWithReload):
    """Migrate legacy companion entries without destroying entity identities."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        if self.config_entry.data.get(CONF_MODE) == MODE_NATIVE:
            return self.async_abort(reason="already_native")
        if user_input is not None and user_input.get(CONF_MIGRATE):
            return await self.async_step_migrate()
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema({vol.Required(CONF_MIGRATE, default=True): bool}),
        )

    async def async_step_migrate(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Replace companion configuration with native tokens on the same HA entry."""
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                tokens, user_id = await self.hass.async_add_executor_job(
                    authenticate_account, user_input[CONF_EMAIL], user_input[CONF_PASSWORD]
                )
            except NativeAuthenticationRequired:
                errors["base"] = "invalid_auth"
            except NativeConnectionError:
                errors["base"] = "cannot_connect"
            except Exception:  # noqa: BLE001 - never expose upstream secrets
                errors["base"] = "cannot_connect"
            else:
                stable_id = f"tonal_{user_id}"
                if any(
                    existing.entry_id != self.config_entry.entry_id
                    and existing.unique_id == stable_id
                    for existing in self.hass.config_entries.async_entries(DOMAIN)
                ):
                    errors["base"] = "already_configured"
                else:
                    # Preserve the entry ID (and existing sensor unique IDs),
                    # while updating the account identity used for deduplication.
                    self.hass.config_entries.async_update_entry(
                        self.config_entry,
                        unique_id=stable_id,
                        data={
                            CONF_MODE: MODE_NATIVE,
                            CONF_NATIVE_USER_ID: user_id,
                            CONF_NATIVE_TOKENS: tokens,
                        },
                        options={},
                    )
                    return self.async_create_entry(title="", data={"native_migrated": True})
        return self.async_show_form(
            step_id="migrate", data_schema=_credentials_schema(), errors=errors
        )
