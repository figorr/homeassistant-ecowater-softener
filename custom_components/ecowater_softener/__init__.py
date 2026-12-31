"""Ecowater Softener integration."""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er

from .const import CONF_DEVICE_SERIAL_NUMBER, DOMAIN
from .coordinator import EcowaterDataCoordinator
from .services import async_setup_services

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

CONFIG_ENTRY_VERSION = 3

MIGRATE_CATEGORIES = {
    "peak_water_flow": EntityCategory.DIAGNOSTIC,
    "salt_type": EntityCategory.DIAGNOSTIC,
    "recharge_end": None,
}

MIGRATE_ENABLED_SENSORS = ("max_days_between_recharges",)

PLATFORMS: list[Platform] = [Platform.SENSOR, Platform.BINARY_SENSOR]

type EcowaterConfigEntry = ConfigEntry[EcowaterDataCoordinator]

OLD_WEEKLY_UNIQUE_ID = "ecowater_{serial}_avg_daily_use_7d"
WEEKLY_UNIQUE_ID = "ecowater_{serial}_weekday_average_use"


def _async_migrate_weekly_sensor(
    hass: HomeAssistant, entry: EcowaterConfigEntry
) -> None:
    """Rename the weekly sensor unique id from 4.4.0 and 4.4.1.

    The unique id used the misleading ``avg_daily_use_7d`` key. Renaming the
    registry entry keeps the entity ID, the history and the customisations.
    """
    serial = entry.data[CONF_DEVICE_SERIAL_NUMBER].lower()
    old_unique_id = OLD_WEEKLY_UNIQUE_ID.format(serial=serial)
    new_unique_id = WEEKLY_UNIQUE_ID.format(serial=serial)

    registry = er.async_get(hass)
    entries = er.async_entries_for_config_entry(registry, entry.entry_id)
    if any(item.unique_id == new_unique_id for item in entries):
        return

    current = next(
        (item for item in entries if item.unique_id == old_unique_id), None
    )
    if current is None:
        return

    registry.async_update_entity(
        current.entity_id,
        new_unique_id=new_unique_id,
        translation_key="weekday_average_use",
    )
    _LOGGER.debug("Migrated weekly sensor unique id to %s", new_unique_id)


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Set up the Ecowater Softener integration."""
    async_setup_services(hass)
    return True


def _async_migrate_entity_categories(registry, serial: str) -> None:
    """Apply the 4.6.1 categories to entries created before it."""
    for key, category in MIGRATE_CATEGORIES.items():
        entity_id = registry.async_get_entity_id(
            "sensor", DOMAIN, f"ecowater_{serial}_{key}"
        )
        if entity_id is not None:
            registry.async_update_entity(entity_id, entity_category=category)


def _async_enable_sensors(registry, serial: str) -> None:
    """Enable sensors that used to be disabled by default.

    Only entries disabled by the integration are enabled; a sensor the user
    disabled on purpose is left untouched.
    """
    for key in MIGRATE_ENABLED_SENSORS:
        entity_id = registry.async_get_entity_id(
            "sensor", DOMAIN, f"ecowater_{serial}_{key}"
        )
        if entity_id is None:
            continue
        entity = registry.async_get(entity_id)
        if entity is None:
            continue
        disabled_by = getattr(entity.disabled_by, "value", entity.disabled_by)
        if disabled_by == "integration":
            registry.async_update_entity(entity_id, disabled_by=None)
            _LOGGER.debug("Enabled %s for existing config entry", entity_id)


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Migrate a config entry created by an older version."""
    if entry.version > CONFIG_ENTRY_VERSION:
        return False

    if entry.version < CONFIG_ENTRY_VERSION:
        serial = entry.data[CONF_DEVICE_SERIAL_NUMBER].lower()
        registry = er.async_get(hass)
        if entry.version == 1:
            _async_migrate_entity_categories(registry, serial)
        if entry.version < 3:
            _async_enable_sensors(registry, serial)
        hass.config_entries.async_update_entry(
            entry, version=CONFIG_ENTRY_VERSION
        )
        _LOGGER.debug("Migrated config entry to version %s", CONFIG_ENTRY_VERSION)

    return True


async def async_setup_entry(hass: HomeAssistant, entry: EcowaterConfigEntry) -> bool:
    """Set up Ecowater Softener from a config entry."""
    # Entries created by 4.2.0 and older have no unique id yet.
    if entry.unique_id is None:
        hass.config_entries.async_update_entry(
            entry, unique_id=entry.data[CONF_DEVICE_SERIAL_NUMBER]
        )

    _async_migrate_weekly_sensor(hass, entry)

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
