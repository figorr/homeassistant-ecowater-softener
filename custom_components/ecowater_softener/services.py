"""Services for the Ecowater Softener integration."""

from __future__ import annotations

from functools import partial
import logging
import time

from homeassistant.const import ATTR_DEVICE_ID
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.service import async_extract_config_entry_ids
import voluptuous as vol

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

SERVICE_REQUEST_UPDATE = "request_update"
SERVICE_ADVANCE_VALVE = "advance_valve"
SERVICE_RESET_WATER_COUNTER = "reset_water_counter"
SERVICE_RESET_PEAK_FLOW = "reset_peak_flow"
SERVICE_RESET_ERROR_CODE = "reset_error_code"

ATTR_CONFIRM = "confirm"

# Minimum seconds between two commands sent to the same device.
COMMAND_COOLDOWN = 30

DEVICE_SCHEMA = vol.Schema(
    {vol.Required(ATTR_DEVICE_ID): cv.string},
    extra=vol.ALLOW_EXTRA,
)

CONFIRM_SCHEMA = DEVICE_SCHEMA.extend({vol.Required(ATTR_CONFIRM): cv.boolean})


def _ensure_service_position(device) -> None:
    """Refuse to advance the valve unless it is in the service position.

    The device may allow skipping phases from its own menu, but a command from
    Home Assistant must not step through a regeneration by accident.
    """
    if not device.has_property("current_valve_position_enum"):
        return
    position = device.valve_position
    if position != "service":
        raise ServiceValidationError(
            "advance_valve is only allowed from the service position "
            f"(current: {position or 'unknown'})"
        )


async def _async_execute(
    hass: HomeAssistant,
    call: ServiceCall,
    method_name: str,
    require_confirm: bool,
) -> None:
    """Run a device command for every selected Ecowater device."""
    if require_confirm and not call.data.get(ATTR_CONFIRM):
        raise ServiceValidationError("Set confirm: true to run this action")

    entry_ids = await async_extract_config_entry_ids(call)
    entries = [
        entry
        for entry_id in entry_ids
        if (entry := hass.config_entries.async_get_entry(entry_id)) is not None
        and entry.domain == DOMAIN
    ]
    if not entries:
        raise HomeAssistantError("Select an Ecowater device")

    for entry in entries:
        coordinator = getattr(entry, "runtime_data", None)
        if coordinator is None:
            raise HomeAssistantError("The Ecowater integration is not set up")
        if not coordinator.last_update_success:
            raise HomeAssistantError(f"{coordinator.serial_number} is offline")

        if method_name == "advance_valve":
            _ensure_service_position(coordinator.data)

        now = time.monotonic()
        if now - coordinator.last_command < COMMAND_COOLDOWN:
            raise ServiceValidationError("Please wait before sending another command")

        method = getattr(coordinator.data, method_name)
        await hass.async_add_executor_job(method)
        coordinator.last_command = now
        _LOGGER.info(
            "Ecowater service %s executed for %s",
            call.service,
            coordinator.serial_number,
        )
        await coordinator.async_request_refresh()


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register the integration services once."""
    if hass.services.has_service(DOMAIN, SERVICE_REQUEST_UPDATE):
        return

    services = {
        SERVICE_REQUEST_UPDATE: ("request_frequent_update", False),
        SERVICE_ADVANCE_VALVE: ("advance_valve", True),
        SERVICE_RESET_WATER_COUNTER: ("reset_water_counter", True),
        SERVICE_RESET_PEAK_FLOW: ("reset_peak_flow", True),
        SERVICE_RESET_ERROR_CODE: ("reset_error_code", True),
    }

    for service, (method_name, require_confirm) in services.items():
        hass.services.async_register(
            DOMAIN,
            service,
            partial(
                _async_execute,
                hass,
                method_name=method_name,
                require_confirm=require_confirm,
            ),
            schema=CONFIRM_SCHEMA if require_confirm else DEVICE_SCHEMA,
        )
