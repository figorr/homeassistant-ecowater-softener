"""Data coordinator for the Ecowater Softener integration."""

from __future__ import annotations

from collections.abc import Callable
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
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

import ecowater_softener

from .const import CONF_DEVICE_SERIAL_NUMBER, DOMAIN, UPDATE_INTERVAL_MINUTES

if TYPE_CHECKING:
    from ecowater_softener import EcowaterAccount, EcowaterDevice

_LOGGER = logging.getLogger(__name__)

# Daily usage, the device clock and the remaining regeneration time are only
# refreshed when the client asks for a frequent update. The EcoWater app does
# this when it is opened; the integration does it when the data is stale.
FREQUENT_PROPERTY = "gallons_used_today"
FREQUENT_STALENESS = 300
FREQUENT_REFRESH_DELAY = 45

DEFAULT_UPDATE_INTERVAL = timedelta(minutes=UPDATE_INTERVAL_MINUTES)
REGEN_UPDATE_INTERVAL = timedelta(minutes=2)


def _update_interval_for(device: "EcowaterDevice") -> timedelta:
    """Return the polling interval, faster while regenerating."""
    return (
        REGEN_UPDATE_INTERVAL
        if device.recharge_recharging
        else DEFAULT_UPDATE_INTERVAL
    )


def _needs_frequent_refresh(device: "EcowaterDevice") -> bool:
    """Return True when the frequent properties are stale."""
    age = device.property_age(FREQUENT_PROPERTY)
    return age is not None and age >= FREQUENT_STALENESS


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
        self._frequent_unsub: Callable[[], None] | None = None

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

        self._apply_update_interval(device)
        self._schedule_frequent_refresh(device)
        return device

    @callback
    def _apply_update_interval(self, device: "EcowaterDevice") -> None:
        """Poll faster while a regeneration is running."""
        interval = _update_interval_for(device)
        if self.update_interval != interval:
            _LOGGER.debug("Ecowater update interval set to %s", interval)
            self.update_interval = interval

    @callback
    def _schedule_frequent_refresh(self, device: "EcowaterDevice") -> None:
        """Ask for a frequent update when the frequent properties are stale."""
        if self._frequent_unsub is not None or not _needs_frequent_refresh(device):
            return
        self.config_entry.async_create_task(
            self.hass, self._async_request_frequent_update(device)
        )

    async def _async_request_frequent_update(self, device: "EcowaterDevice") -> None:
        """Request a fresh push and refresh the coordinator when it arrives."""
        try:
            await self.hass.async_add_executor_job(device.request_frequent_update)
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Could not request a frequent update: %s", err)
            return

        if self._frequent_unsub is None:
            self._frequent_unsub = async_call_later(
                self.hass,
                FREQUENT_REFRESH_DELAY,
                self._async_frequent_refresh_done,
            )

    @callback
    def _async_frequent_refresh_done(self, _now) -> None:
        """Refresh the data after the frequent update delay."""
        self._frequent_unsub = None
        self.config_entry.async_create_task(
            self.hass, self.async_request_refresh()
        )

    async def async_shutdown(self) -> None:
        """Cancel pending work before shutting down."""
        if self._frequent_unsub is not None:
            self._frequent_unsub()
            self._frequent_unsub = None
        await super().async_shutdown()
