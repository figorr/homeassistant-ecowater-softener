"""Sensor platform for the Ecowater Softener integration."""

from __future__ import annotations

from dataclasses import dataclass
import logging

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    UnitOfMass,
    UnitOfTime,
    UnitOfVolume,
    UnitOfVolumeFlowRate,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import StateType
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import EcowaterConfigEntry
from .const import (
    CURRENT_WATER_FLOW,
    DAYS_SINCE_RECHARGE,
    DAYS_UNTIL_OUT_OF_SALT,
    DOMAIN,
    LAST_API_CALL_SUCCESSFUL,
    LAST_RECHARGE,
    MANUFACTURER,
    OUT_OF_SALT_ON,
    RECHARGE_ENABLED,
    RECHARGE_STATUS,
    ROCK_REMOVED,
    ROCK_REMOVED_DAILY_AVERAGE,
    SALT_LEVEL_PERCENTAGE,
    SALT_TYPE,
    STATUS,
    WATER_AVAILABLE,
    WATER_USAGE_DAILY_AVERAGE,
    WATER_USAGE_TODAY,
)
from .coordinator import EcowaterDataCoordinator

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, kw_only=True)
class EcowaterSensorEntityDescription(SensorEntityDescription):
    """Describe an Ecowater sensor.

    ``required_properties`` lists the raw Ayla properties that must be reported
    by the device for the entity to be created. Sensors without them (``status``
    and ``last_api_call_successful``) are always created.
    """

    required_properties: tuple[str, ...] = ()


SENSOR_TYPES: tuple[EcowaterSensorEntityDescription, ...] = (
    EcowaterSensorEntityDescription(
        key=WATER_AVAILABLE,
        translation_key="water_available",
        icon="mdi:water",
        device_class=SensorDeviceClass.WATER,
        state_class=SensorStateClass.TOTAL,
        native_unit_of_measurement=UnitOfVolume.GALLONS,
        required_properties=("treated_water_avail_gals",),
    ),
    EcowaterSensorEntityDescription(
        key=WATER_USAGE_TODAY,
        translation_key="water_usage_today",
        icon="mdi:water",
        device_class=SensorDeviceClass.WATER,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfVolume.GALLONS,
        required_properties=("gallons_used_today",),
    ),
    EcowaterSensorEntityDescription(
        key=WATER_USAGE_DAILY_AVERAGE,
        translation_key="water_usage_daily_average",
        icon="mdi:water",
        device_class=SensorDeviceClass.WATER,
        state_class=SensorStateClass.TOTAL,
        native_unit_of_measurement=UnitOfVolume.GALLONS,
        required_properties=("avg_daily_use_gals",),
    ),
    EcowaterSensorEntityDescription(
        key=CURRENT_WATER_FLOW,
        translation_key="current_water_flow",
        icon="mdi:water",
        device_class=SensorDeviceClass.VOLUME_FLOW_RATE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfVolumeFlowRate.GALLONS_PER_MINUTE,
        required_properties=("current_water_flow_gpm",),
    ),
    EcowaterSensorEntityDescription(
        key=SALT_LEVEL_PERCENTAGE,
        translation_key="salt_level_percentage",
        icon="mdi:altimeter",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        required_properties=("salt_level_tenths",),
    ),
    EcowaterSensorEntityDescription(
        key=OUT_OF_SALT_ON,
        translation_key="out_of_salt_on",
        icon="mdi:calendar",
        device_class=SensorDeviceClass.DATE,
        required_properties=("out_of_salt_estimate_days",),
    ),
    EcowaterSensorEntityDescription(
        key=DAYS_UNTIL_OUT_OF_SALT,
        translation_key="days_until_out_of_salt",
        icon="mdi:calendar",
        native_unit_of_measurement=UnitOfTime.DAYS,
        required_properties=("out_of_salt_estimate_days",),
    ),
    EcowaterSensorEntityDescription(
        key=SALT_TYPE,
        translation_key="salt_type",
        icon="mdi:shaker-outline",
        required_properties=("salt_type_enum",),
    ),
    EcowaterSensorEntityDescription(
        key=LAST_RECHARGE,
        translation_key="last_recharge_date",
        icon="mdi:calendar",
        device_class=SensorDeviceClass.DATE,
        required_properties=("days_since_last_regen",),
    ),
    EcowaterSensorEntityDescription(
        key=DAYS_SINCE_RECHARGE,
        translation_key="days_since_recharge",
        icon="mdi:calendar",
        native_unit_of_measurement=UnitOfTime.DAYS,
        required_properties=("days_since_last_regen",),
    ),
    EcowaterSensorEntityDescription(
        key=RECHARGE_ENABLED,
        translation_key="recharge_enabled",
        icon="mdi:refresh",
        required_properties=("regen_enable_enum",),
    ),
    EcowaterSensorEntityDescription(
        key=RECHARGE_STATUS,
        translation_key="recharge_status",
        icon="mdi:refresh",
        required_properties=("regen_status_enum",),
    ),
    EcowaterSensorEntityDescription(
        key=ROCK_REMOVED,
        translation_key="rock_removed",
        icon="mdi:grain",
        device_class=SensorDeviceClass.WEIGHT,
        state_class=SensorStateClass.TOTAL,
        native_unit_of_measurement=UnitOfMass.POUNDS,
        required_properties=("total_rock_removed_lbs",),
    ),
    EcowaterSensorEntityDescription(
        key=ROCK_REMOVED_DAILY_AVERAGE,
        translation_key="rock_removed_daily_average",
        icon="mdi:grain",
        device_class=SensorDeviceClass.WEIGHT,
        state_class=SensorStateClass.TOTAL,
        native_unit_of_measurement=UnitOfMass.POUNDS,
        required_properties=("daily_avg_rock_removed_lbs",),
    ),
    EcowaterSensorEntityDescription(
        key=LAST_API_CALL_SUCCESSFUL,
        translation_key="last_api_call_successful",
        icon="mdi:calendar-clock",
        device_class=SensorDeviceClass.TIMESTAMP,
    ),
    EcowaterSensorEntityDescription(
        key=STATUS,
        translation_key="status",
        icon="mdi:lan-connect",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EcowaterConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Ecowater sensors."""
    coordinator = entry.runtime_data
    device = coordinator.data

    entities: list[EcowaterSensor] = []
    for description in SENSOR_TYPES:
        missing = [
            name
            for name in description.required_properties
            if not device.has_property(name)
        ]
        if missing:
            _LOGGER.debug(
                "Not creating sensor %s: device does not report %s",
                description.key,
                ", ".join(missing),
            )
            continue
        entities.append(EcowaterSensor(coordinator, description))

    async_add_entities(entities)


class EcowaterSensor(CoordinatorEntity[EcowaterDataCoordinator], SensorEntity):
    """Representation of an Ecowater sensor."""

    _attr_has_entity_name = True
    entity_description: EcowaterSensorEntityDescription

    def __init__(
        self,
        coordinator: EcowaterDataCoordinator,
        description: EcowaterSensorEntityDescription,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = (
            f"ecowater_{coordinator.serial_number.lower()}_{description.key}"
        )

    @property
    def native_value(self) -> StateType:
        """Return the current value of the sensor."""
        return getattr(self.coordinator.data, self.entity_description.key)

    @property
    def device_info(self) -> DeviceInfo:
        """Return the device information."""
        device = self.coordinator.data
        info = DeviceInfo(
            identifiers={(DOMAIN, self.coordinator.serial_number)},
            name=f"{MANUFACTURER} {self.coordinator.serial_number}",
            manufacturer=MANUFACTURER,
            serial_number=self.coordinator.serial_number,
        )
        if device.model:
            info["model"] = device.model
        if device.software_version:
            info["sw_version"] = device.software_version
        return info
