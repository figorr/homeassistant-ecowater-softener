"""Config flow for the Ecowater Softener integration."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

from ayla_iot_unofficial import AylaAuthError, AylaError
import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME

import ecowater_softener

from .const import CONF_DEVICE_SERIAL_NUMBER, DOMAIN

_LOGGER = logging.getLogger(__name__)

USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_USERNAME): str,
        vol.Required(CONF_PASSWORD): str,
    }
)

REAUTH_SCHEMA = vol.Schema({vol.Required(CONF_PASSWORD): str})


class EcowaterConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the Ecowater config flow."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize the flow."""
        self._username: str | None = None
        self._password: str | None = None
        self._devices: list[str] = []

    async def _async_get_devices(self, username: str, password: str) -> list[str]:
        """Log in with the given credentials and return the serial numbers."""

        def _get_devices() -> list[str]:
            account = ecowater_softener.EcowaterAccount(username, password)
            return [device.serial_number for device in account.get_devices()]

        return await self.hass.async_add_executor_job(_get_devices)

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                devices = await self._async_get_devices(
                    user_input[CONF_USERNAME], user_input[CONF_PASSWORD]
                )
            except AylaAuthError:
                errors["base"] = "login_fail"
            except AylaError:
                errors["base"] = "cannot_connect"
            except Exception:  # noqa: BLE001
                _LOGGER.exception("Unexpected error validating Ecowater credentials")
                errors["base"] = "unknown"
            else:
                configured = {
                    entry.data.get(CONF_DEVICE_SERIAL_NUMBER)
                    for entry in self._async_current_entries()
                }
                self._devices = [
                    serial for serial in devices if serial not in configured
                ]
                if not self._devices:
                    return self.async_abort(reason="no_available_devices")
                self._username = user_input[CONF_USERNAME]
                self._password = user_input[CONF_PASSWORD]
                return await self.async_step_device()

        return self.async_show_form(
            step_id="user", data_schema=USER_SCHEMA, errors=errors
        )

    async def async_step_device(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pick the device to add."""
        if user_input is not None:
            serial_number = user_input[CONF_DEVICE_SERIAL_NUMBER]
            await self.async_set_unique_id(serial_number)
            self._abort_if_unique_id_configured()

            return self.async_create_entry(
                title=f"Ecowater {serial_number}",
                data={
                    CONF_USERNAME: self._username,
                    CONF_PASSWORD: self._password,
                    CONF_DEVICE_SERIAL_NUMBER: serial_number,
                },
            )

        return self.async_show_form(
            step_id="device",
            data_schema=vol.Schema(
                {vol.Required(CONF_DEVICE_SERIAL_NUMBER): vol.In(self._devices)}
            ),
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        """Handle a request to reauthenticate an existing entry."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for a new password and validate it."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}

        if user_input is not None:
            try:
                await self._async_get_devices(
                    entry.data[CONF_USERNAME], user_input[CONF_PASSWORD]
                )
            except AylaAuthError:
                errors["base"] = "login_fail"
            except AylaError:
                errors["base"] = "cannot_connect"
            except Exception:  # noqa: BLE001
                _LOGGER.exception("Unexpected error validating Ecowater credentials")
                errors["base"] = "unknown"
            else:
                return self.async_update_reload_and_abort(
                    entry,
                    data_updates={CONF_PASSWORD: user_input[CONF_PASSWORD]},
                )

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=REAUTH_SCHEMA,
            description_placeholders={"username": entry.data[CONF_USERNAME]},
            errors=errors,
        )
