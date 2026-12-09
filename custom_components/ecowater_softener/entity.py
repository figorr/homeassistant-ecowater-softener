"""Shared entity helpers for the Ecowater Softener integration."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER
from .coordinator import EcowaterDataCoordinator


class EcowaterEntity(CoordinatorEntity[EcowaterDataCoordinator]):
    """Base entity with the device information and the stable unique id."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: EcowaterDataCoordinator, description_key: str) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self._attr_unique_id = (
            f"ecowater_{coordinator.serial_number.lower()}_{description_key}"
        )

    @property
    def device_info(self) -> DeviceInfo:
        """Return the device information."""
        device = self.coordinator.data
        return DeviceInfo(
            identifiers={(DOMAIN, self.coordinator.serial_number)},
            name=f"{MANUFACTURER} {self.coordinator.serial_number}",
            manufacturer=MANUFACTURER,
            serial_number=self.coordinator.serial_number,
            model=device.model,
            sw_version=device.software_version,
        )
