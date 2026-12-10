"""Data coordinator for the Ecowater Softener integration."""

from __future__ import annotations

from datetime import timedelta
import logging
from typing import TYPE_CHECKING

from ayla_iot_unofficial import (
    AylaAuthError,
    AylaAuthExpiringError,
    AylaError,
    AylaNotAuthedError,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

import ecowater_softener

from .const import CONF_DEVICE_SERIAL_NUMBER, DOMAIN, UPDATE_INTERVAL_MINUTES

if TYPE_CHECKING:
    from ecowater_softener import EcowaterAccount, EcowaterDevice

_LOGGER = logging.getLogger(__name__)


class EcowaterDataCoordinator(DataUpdateCoordinator["EcowaterDevice"]):
    """Fetch data from the Ecowater cloud once and share it with all entities.

    The account is signed in once during setup. The regular poll only asks the
    device for its properties; it never re-authenticates nor creates a new API
    session, and it never blocks the executor waiting for the softener.
    """

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {entry.data[CONF_DEVICE_SERIAL_NUMBER]}",
            update_interval=timedelta(minutes=UPDATE_INTERVAL_MINUTES),
        )
        self.serial_number: str = entry.data[CONF_DEVICE_SERIAL_NUMBER]
        self.last_command: float = 0.0
        self._account: EcowaterAccount | None = None
        self._device: EcowaterDevice | None = None

    async def async_refresh_auth(self) -> None:
        """Refresh the Ayla session using the stored refresh token."""
        if self._account is None:
            await self._async_login()
            return
        await self.hass.async_add_executor_job(self._account.ayla_api.refresh_auth)

    async def _async_login(self) -> "EcowaterDevice":
        """Sign in to the Ecowater cloud and find our device."""
        entry = self.config_entry
        username = entry.data[CONF_USERNAME]
        password = entry.data[CONF_PASSWORD]

        def _login() -> tuple["EcowaterAccount", list["EcowaterDevice"]]:
            account = ecowater_softener.EcowaterAccount(username, password)
            return account, account.get_devices()

        try:
            account, devices = await self.hass.async_add_executor_job(_login)
        except AylaAuthError as err:
            raise ConfigEntryAuthFailed("Invalid Ecowater credentials") from err
        except AylaError as err:
            raise UpdateFailed(f"Error connecting to the Ecowater cloud: {err}") from err
        except Exception as err:  # noqa: BLE001
            raise UpdateFailed(f"Unexpected error connecting to Ecowater: {err}") from err

        device = next(
            (item for item in devices if item.serial_number == self.serial_number),
            None,
        )
        if device is None:
            raise UpdateFailed(
                f"Device {self.serial_number} is not available in the Ecowater account"
            )

        self._account = account
        self._device = device
        return device

    async def _async_update_data(self) -> "EcowaterDevice":
        """Fetch the latest properties of the device."""
        device = self._device or await self._async_login()

        try:
            await self.hass.async_add_executor_job(device.update)
        except AylaAuthExpiringError:
            _LOGGER.debug("Ayla session is expiring, refreshing it")
            try:
                await self.async_refresh_auth()
                await self.hass.async_add_executor_job(device.update)
            except AylaError as err:
                raise ConfigEntryAuthFailed(
                    "Could not refresh the Ecowater session"
                ) from err
            except Exception as err:  # noqa: BLE001
                raise UpdateFailed(f"Error updating Ecowater data: {err}") from err
        except AylaNotAuthedError as err:
            raise ConfigEntryAuthFailed("Ecowater session is no longer valid") from err
        except AylaError as err:
            raise UpdateFailed(f"Error communicating with the Ecowater cloud: {err}") from err
        except Exception as err:  # noqa: BLE001
            raise UpdateFailed(f"Unexpected error updating Ecowater data: {err}") from err

        return device
