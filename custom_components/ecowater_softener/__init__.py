"""Ecowater Softener integration."""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .const import CONF_DEVICE_SERIAL_NUMBER, DOMAIN
from .coordinator import EcowaterDataCoordinator

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.SENSOR, Platform.BINARY_SENSOR]

type EcowaterConfigEntry = ConfigEntry[EcowaterDataCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: EcowaterConfigEntry) -> bool:
    """Set up Ecowater Softener from a config entry."""
    # Entries created by 4.2.0 and older have no unique id yet.
    if entry.unique_id is None:
        hass.config_entries.async_update_entry(
            entry, unique_id=entry.data[CONF_DEVICE_SERIAL_NUMBER]
        )

    coordinator = EcowaterDataCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: EcowaterConfigEntry) -> bool:
    """Unload a config entry."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.async_shutdown()
    return unloaded
