"""Sensor platform for the Ecowater Softener integration."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
import logging

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfMass,
    UnitOfRatio,
    UnitOfTime,
    UnitOfVolume,
    UnitOfVolumeFlowRate,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import StateType
from homeassistant.util import dt as dt_util

from . import EcowaterConfigEntry
from .const import (
    AVG_DAILY_USE_7D,
    AVG_DAYS_BETWEEN_RECHARGES,
    AVG_SALT_PER_RECHARGE,
    AVERAGE_EXHAUSTION,
    CAPACITY_REMAINING,
    CURRENT_WATER_FLOW,
    DAYS_IN_OPERATION,
    DAYS_SINCE_LAST_TIME_LOSS,
    DAYS_SINCE_RECHARGE,
    DAYS_UNTIL_NEXT_RECHARGE,
    DAYS_UNTIL_OUT_OF_SALT,
    EFFICIENCY_MODE,
    ERROR_CODE,
    FLOW_MONITOR_MIN_RATE,
    FLOW_MONITOR_TRIP_SECONDS,
    HARDNESS_PPM,
    IRON_LEVEL_PPM,
    LAST_API_CALL_SUCCESSFUL,
    LAST_RECHARGE,
    LONGEST_REC_OUTAGE_MINS,
    LOW_SALT_TRIP_LEVEL_DAYS,
    MAX_DAYS_BETWEEN_RECHARGES,
    NEXT_RECHARGE,
    OPERATING_CAPACITY_GRAINS,
    OUT_OF_SALT_ON,
    PEAK_WATER_FLOW,
    POWER_OUTAGE_COUNT,
    RECHARGE_ENABLED,
    RECHARGE_END,
    RECHARGE_STATUS,
    RECHARGE_TIME,
    RECHARGE_TIME_REMAINING,
    ROCK_REMOVED,
    ROCK_REMOVED_DAILY_AVERAGE,
    ROCK_REMOVED_SINCE_RECHARGE,
    SALT_EFFICIENCY,
    SALT_LEVEL_PERCENTAGE,
    SALT_TYPE,
    SERVICE_REMINDER_MONTHS,
    STATUS,
    TIME_LOST_EVENTS,
    TOTAL_RECHARGES,
    TOTAL_SALT_USED,
    TOTAL_WATER_USED,
    UNTREATED_WATER,
    VALVE_POSITION,
    WATER_AVAILABLE,
    WATER_USAGE_DAILY_AVERAGE,
    WATER_USAGE_TODAY,
)
from .coordinator import EcowaterDataCoordinator
from .entity import EcowaterEntity
from .recharge import days_until, next_recharge_datetime

_LOGGER = logging.getLogger(__name__)

TOTAL_WATER_USED_PROPERTIES = (
    "total_water_used_gals",
    "total_outlet_water_gals",
    "water_counter_gals",
)


@dataclass(frozen=True, kw_only=True)
class EcowaterSensorEntityDescription(SensorEntityDescription):
    """Describe an Ecowater sensor.

    ``required_properties`` lists the raw Ayla properties that must all be
    reported by the device for the entity to be created.
    ``required_any_properties`` lists alternatives: at least one of them must be
    present. ``required_property_groups`` lists alternative groups: at least one
    group must have all its properties present. Sensors with none of these
    (``status`` and ``last_api_call_successful``) are always created.
    """

    required_properties: tuple[str, ...] = ()
    required_any_properties: tuple[str, ...] = ()
    required_property_groups: tuple[tuple[str, ...], ...] = ()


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
        key=TOTAL_WATER_USED,
        translation_key="total_water_used",
        icon="mdi:water-check",
        device_class=SensorDeviceClass.WATER,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfVolume.GALLONS,
        required_any_properties=TOTAL_WATER_USED_PROPERTIES,
    ),
    EcowaterSensorEntityDescription(
        key=AVG_DAILY_USE_7D,
        translation_key="weekday_average_use",
        icon="mdi:water",
        device_class=SensorDeviceClass.WATER,
        state_class=SensorStateClass.TOTAL,
        native_unit_of_measurement=UnitOfVolume.GALLONS,
        required_any_properties=(
            "avg_daily_use_day_1_gals",
            "avg_daily_use_day_2_gals",
            "avg_daily_use_day_3_gals",
            "avg_daily_use_day_4_gals",
            "avg_daily_use_day_5_gals",
            "avg_daily_use_day_6_gals",
            "avg_daily_use_day_7_gals",
        ),
    ),
    EcowaterSensorEntityDescription(
        key=UNTREATED_WATER,
        translation_key="untreated_water",
        icon="mdi:water-off",
        device_class=SensorDeviceClass.WATER,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfVolume.GALLONS,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        required_properties=("total_untreated_water_gals",),
    ),
    EcowaterSensorEntityDescription(
        key=CAPACITY_REMAINING,
        translation_key="capacity_remaining",
        icon="mdi:water-percent",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        required_properties=("capacity_remaining_percent",),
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
        key=PEAK_WATER_FLOW,
        translation_key="peak_water_flow",
        icon="mdi:water-outline",
        device_class=SensorDeviceClass.VOLUME_FLOW_RATE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfVolumeFlowRate.GALLONS_PER_MINUTE,
        entity_category=EntityCategory.DIAGNOSTIC,
        required_properties=("peak_water_flow_gpm",),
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
        entity_category=EntityCategory.DIAGNOSTIC,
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
        key=RECHARGE_TIME,
        translation_key="recharge_time",
        icon="mdi:clock-outline",
        required_properties=("regen_time_secs",),
    ),
    EcowaterSensorEntityDescription(
        key=NEXT_RECHARGE,
        translation_key="next_recharge",
        icon="mdi:calendar-clock",
        device_class=SensorDeviceClass.TIMESTAMP,
        required_property_groups=(
            ("next_regen_date_time",),
            ("next_regen_on_date",),
            ("days_since_last_regen", "max_days_between_regens", "regen_time_secs"),
        ),
    ),
    EcowaterSensorEntityDescription(
        key=DAYS_UNTIL_NEXT_RECHARGE,
        translation_key="days_until_next_recharge",
        icon="mdi:calendar-arrow-right",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTime.DAYS,
        required_property_groups=(
            ("next_regen_date_time",),
            ("next_regen_on_date",),
            ("days_since_last_regen", "max_days_between_regens", "regen_time_secs"),
        ),
    ),
    EcowaterSensorEntityDescription(
        key=RECHARGE_TIME_REMAINING,
        translation_key="recharge_time_remaining",
        icon="mdi:timer-sand",
        device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        required_properties=("regen_time_rem_secs",),
    ),
    EcowaterSensorEntityDescription(
        key=RECHARGE_END,
        translation_key="recharge_end",
        icon="mdi:timer-check",
        device_class=SensorDeviceClass.TIMESTAMP,
        required_properties=("regen_time_rem_secs",),
    ),
    EcowaterSensorEntityDescription(
        key=VALVE_POSITION,
        translation_key="valve_position",
        icon="mdi:valve",
        required_properties=("current_valve_position_enum",),
    ),
    EcowaterSensorEntityDescription(
        key=AVG_DAYS_BETWEEN_RECHARGES,
        translation_key="avg_days_between_recharges",
        icon="mdi:calendar-sync",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTime.DAYS,
        required_properties=("avg_days_between_regens",),
    ),
    EcowaterSensorEntityDescription(
        key=AVG_SALT_PER_RECHARGE,
        translation_key="avg_salt_per_recharge",
        icon="mdi:shaker-outline",
        device_class=SensorDeviceClass.WEIGHT,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfMass.POUNDS,
        required_properties=("avg_salt_per_regen_lbs",),
    ),
    EcowaterSensorEntityDescription(
        key=TOTAL_SALT_USED,
        translation_key="total_salt_used",
        icon="mdi:shaker-outline",
        device_class=SensorDeviceClass.WEIGHT,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfMass.POUNDS,
        required_properties=("total_salt_use_lbs",),
    ),
    EcowaterSensorEntityDescription(
        key=TOTAL_RECHARGES,
        translation_key="total_recharges",
        icon="mdi:counter",
        state_class=SensorStateClass.TOTAL_INCREASING,
        required_properties=("total_regens",),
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
        key=ROCK_REMOVED_SINCE_RECHARGE,
        translation_key="rock_removed_since_recharge",
        icon="mdi:grain",
        device_class=SensorDeviceClass.WEIGHT,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfMass.POUNDS,
        required_properties=("rock_removed_since_rech_lbs",),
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
        key=DAYS_IN_OPERATION,
        translation_key="days_in_operation",
        icon="mdi:calendar-clock",
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfTime.DAYS,
        entity_category=EntityCategory.DIAGNOSTIC,
        required_properties=("days_in_operation",),
    ),
    EcowaterSensorEntityDescription(
        key=ERROR_CODE,
        translation_key="error_code",
        icon="mdi:alert-circle-outline",
        entity_category=EntityCategory.DIAGNOSTIC,
        required_properties=("error_code",),
    ),
    EcowaterSensorEntityDescription(
        key=POWER_OUTAGE_COUNT,
        translation_key="power_outage_count",
        icon="mdi:power-plug-off",
        state_class=SensorStateClass.TOTAL_INCREASING,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        required_properties=("power_outage_count",),
    ),
    EcowaterSensorEntityDescription(
        key=TIME_LOST_EVENTS,
        translation_key="time_lost_events",
        icon="mdi:clock-alert-outline",
        state_class=SensorStateClass.TOTAL_INCREASING,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        required_properties=("time_lost_events",),
    ),
    EcowaterSensorEntityDescription(
        key=DAYS_SINCE_LAST_TIME_LOSS,
        translation_key="days_since_last_time_loss",
        icon="mdi:clock-alert",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTime.DAYS,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        required_properties=("days_since_last_time_loss",),
    ),
    EcowaterSensorEntityDescription(
        key=LONGEST_REC_OUTAGE_MINS,
        translation_key="longest_rec_outage_mins",
        icon="mdi:timer-alert-outline",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        required_properties=("longest_rec_outage_mins",),
    ),
    EcowaterSensorEntityDescription(
        key=OPERATING_CAPACITY_GRAINS,
        translation_key="operating_capacity_grains",
        icon="mdi:water-check",
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        required_properties=("operating_capacity_grains",),
    ),
    EcowaterSensorEntityDescription(
        key=MAX_DAYS_BETWEEN_RECHARGES,
        translation_key="max_days_between_recharges",
        icon="mdi:calendar-range",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTime.DAYS,
        entity_category=EntityCategory.DIAGNOSTIC,
        required_properties=("max_days_between_regens",),
    ),
    EcowaterSensorEntityDescription(
        key=LOW_SALT_TRIP_LEVEL_DAYS,
        translation_key="low_salt_trip_level_days",
        icon="mdi:calendar-alert",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTime.DAYS,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        required_properties=("low_salt_trip_level_days",),
    ),
    EcowaterSensorEntityDescription(
        key=IRON_LEVEL_PPM,
        translation_key="iron_level_ppm",
        icon="mdi:molecule",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfRatio.PARTS_PER_MILLION,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        required_properties=("iron_level_tenths_ppm",),
    ),
    EcowaterSensorEntityDescription(
        key=FLOW_MONITOR_MIN_RATE,
        translation_key="flow_monitor_min_rate",
        icon="mdi:water-pump",
        device_class=SensorDeviceClass.VOLUME_FLOW_RATE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfVolumeFlowRate.GALLONS_PER_MINUTE,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        required_properties=("flow_monitor_min_rate_gpm",),
    ),
    EcowaterSensorEntityDescription(
        key=FLOW_MONITOR_TRIP_SECONDS,
        translation_key="flow_monitor_trip_seconds",
        icon="mdi:timer-outline",
        device_class=SensorDeviceClass.DURATION,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        required_properties=("flow_monitor_trip_sec",),
    ),
    EcowaterSensorEntityDescription(
        key=SERVICE_REMINDER_MONTHS,
        translation_key="service_reminder_months",
        icon="mdi:calendar-month",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        required_properties=("service_reminder_months",),
    ),
    EcowaterSensorEntityDescription(
        key=HARDNESS_PPM,
        translation_key="hardness_ppm",
        icon="mdi:water-opacity",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfRatio.PARTS_PER_MILLION,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        required_properties=("hardness_grains",),
    ),
    EcowaterSensorEntityDescription(
        key=SALT_EFFICIENCY,
        translation_key="salt_efficiency",
        icon="mdi:shaker-outline",
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        required_properties=("salt_effic_grains_per_lb",),
    ),
    EcowaterSensorEntityDescription(
        key=EFFICIENCY_MODE,
        translation_key="efficiency_mode",
        icon="mdi:leaf",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        required_properties=("efficiency_mode_enum",),
    ),
    EcowaterSensorEntityDescription(
        key=AVERAGE_EXHAUSTION,
        translation_key="average_exhaustion",
        icon="mdi:gauge",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        required_properties=("average_exhaustion_percent",),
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


def _recharge_end(device) -> datetime | None:
    """Return the estimated end of the current regeneration, or None."""
    seconds = device.recharge_time_remaining
    if not seconds or seconds <= 0:
        return None
    return dt_util.utcnow() + timedelta(seconds=seconds)


def _next_recharge(device) -> datetime | None:
    """Return the next regeneration reported by the device or estimated."""
    reported = device.next_recharge_datetime
    if reported is not None:
        if reported.tzinfo is None:
            reported = reported.replace(tzinfo=dt_util.now().tzinfo)
        return reported

    device_time_seconds = None
    current_time = device.current_time
    if current_time is not None:
        elapsed = device.property_age("current_time_secs") or 0.0
        device_time_seconds = int(
            (
                current_time.hour * 3600
                + current_time.minute * 60
                + current_time.second
                + elapsed
            )
            % 86400
        )
    return next_recharge_datetime(
        now=dt_util.now(),
        days_since_last_recharge=device.last_recharge_days,
        max_days_between_recharges=device.max_days_between_recharges,
        recharge_time_seconds=device.recharge_time_seconds,
        device_time_seconds=device_time_seconds,
        recharge_enabled=device.recharge_enabled,
        recharging=device.recharge_recharging,
    )


def _days_until_next_recharge(device) -> int | None:
    """Return the whole days left until the next forced regeneration."""
    return days_until(_next_recharge(device), dt_util.now())


def _is_supported(
    device, description: EcowaterSensorEntityDescription
) -> bool:
    """Return True when the device reports everything the sensor needs."""
    if any(
        not device.has_property(name) for name in description.required_properties
    ):
        return False
    if description.required_any_properties and not device.has_any_property(
        *description.required_any_properties
    ):
        return False
    if description.required_property_groups and not any(
        all(device.has_property(name) for name in group)
        for group in description.required_property_groups
    ):
        return False
    return True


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
        if not _is_supported(device, description):
            _LOGGER.debug(
                "Not creating sensor %s: the device does not report its properties",
                description.key,
            )
            continue
        entities.append(EcowaterSensor(coordinator, description))

    async_add_entities(entities)


class EcowaterSensor(EcowaterEntity, SensorEntity):
    """Representation of an Ecowater sensor."""

    entity_description: EcowaterSensorEntityDescription

    def __init__(
        self,
        coordinator: EcowaterDataCoordinator,
        description: EcowaterSensorEntityDescription,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> StateType:
        """Return the current value of the sensor."""
        device = self.coordinator.data
        key = self.entity_description.key
        if key == RECHARGE_END:
            return _recharge_end(device)
        if key == RECHARGE_TIME:
            recharge_time = device.recharge_time
            return None if recharge_time is None else recharge_time.strftime("%H:%M")
        if key == NEXT_RECHARGE:
            return _next_recharge(device)
        if key == DAYS_UNTIL_NEXT_RECHARGE:
            return _days_until_next_recharge(device)
        return getattr(device, key)

    @property
    def extra_state_attributes(self) -> dict[str, object] | None:
        """Expose the inputs of the next recharge estimate."""
        if self.entity_description.key != NEXT_RECHARGE:
            return None
        device = self.coordinator.data
        attributes: dict[str, object] = {
            "source": "device"
            if device.next_recharge_datetime is not None
            else "max_days"
        }
        recharge_time = device.recharge_time
        if recharge_time is not None:
            attributes["recharge_time"] = recharge_time.strftime("%H:%M")
        if device.max_days_between_recharges is not None:
            attributes["max_days_between_recharges"] = device.max_days_between_recharges
        if device.last_recharge_days is not None:
            attributes["days_since_last_recharge"] = device.last_recharge_days
        days_left = _days_until_next_recharge(device)
        if days_left is not None:
            attributes["days_until"] = days_left
        return attributes
