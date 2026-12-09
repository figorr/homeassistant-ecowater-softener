"""Binary sensor platform for the Ecowater Softener integration."""

from __future__ import annotations

from dataclasses import dataclass
import logging

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import EcowaterConfigEntry
from .const import (
    DEPLETION_ALERT,
    ERROR_CODE_ALERT,
    EXCESSIVE_WATER_USE_ALERT,
    FLOW_MONITOR_ALERT,
    LOW_SALT_ALERT,
    SERVICE_REMINDER_ALERT,
)
from .coordinator import EcowaterDataCoordinator
from .entity import EcowaterEntity

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, kw_only=True)
class EcowaterBinarySensorEntityDescription(BinarySensorEntityDescription):
    """Describe an Ecowater binary sensor.

    ``required_property`` is the raw Ayla property (0/1) the alert comes from.
    """

    required_property: str


BINARY_SENSOR_TYPES: tuple[EcowaterBinarySensorEntityDescription, ...] = (
    EcowaterBinarySensorEntityDescription(
        key=LOW_SALT_ALERT,
        translation_key="low_salt_alert",
        device_class=BinarySensorDeviceClass.PROBLEM,
        required_property="low_salt_alert",
    ),
    EcowaterBinarySensorEntityDescription(
        key=DEPLETION_ALERT,
        translation_key="depletion_alert",
        device_class=BinarySensorDeviceClass.PROBLEM,
        required_property="depletion_alert",
    ),
    EcowaterBinarySensorEntityDescription(
        key=EXCESSIVE_WATER_USE_ALERT,
        translation_key="excessive_water_use_alert",
        device_class=BinarySensorDeviceClass.PROBLEM,
        required_property="excessive_water_use_alert",
    ),
    EcowaterBinarySensorEntityDescription(
        key=FLOW_MONITOR_ALERT,
        translation_key="flow_monitor_alert",
        device_class=BinarySensorDeviceClass.PROBLEM,
        required_property="flow_monitor_alert",
    ),
    EcowaterBinarySensorEntityDescription(
        key=SERVICE_REMINDER_ALERT,
        translation_key="service_reminder_alert",
        device_class=BinarySensorDeviceClass.PROBLEM,
        required_property="service_reminder_alert",
    ),
    EcowaterBinarySensorEntityDescription(
        key=ERROR_CODE_ALERT,
        translation_key="error_code_alert",
        device_class=BinarySensorDeviceClass.PROBLEM,
        required_property="error_code_alert",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EcowaterConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Ecowater binary sensors."""
    coordinator = entry.runtime_data
    device = coordinator.data

    entities: list[EcowaterBinarySensor] = []
    for description in BINARY_SENSOR_TYPES:
        if not device.has_property(description.required_property):
            _LOGGER.debug(
                "Not creating binary sensor %s: the device does not report %s",
                description.key,
                description.required_property,
            )
            continue
        entities.append(EcowaterBinarySensor(coordinator, description))

    async_add_entities(entities)


class EcowaterBinarySensor(EcowaterEntity, BinarySensorEntity):
    """Representation of an Ecowater alert."""

    entity_description: EcowaterBinarySensorEntityDescription

    def __init__(
        self,
        coordinator: EcowaterDataCoordinator,
        description: EcowaterBinarySensorEntityDescription,
    ) -> None:
        """Initialize the binary sensor."""
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def is_on(self) -> bool | None:
        """Return True when the alert is active."""
        return getattr(self.coordinator.data, self.entity_description.key)
