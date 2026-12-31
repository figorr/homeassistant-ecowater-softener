"""Helpers to estimate the next regeneration from the device properties."""

from __future__ import annotations

from datetime import datetime, timedelta
import math

SECONDS_PER_DAY = 86400


def next_recharge_datetime(
    *,
    now: datetime,
    days_since_last_recharge: int | None,
    max_days_between_recharges: int | None,
    recharge_time_seconds: int | None,
    device_time_seconds: int | None = None,
    recharge_enabled: bool | None = True,
    recharging: bool | None = False,
) -> datetime | None:
    """Return the next regeneration forced by the maximum days setting.

    The device increments ``days_since_last_regen`` once a day at the
    programmed recharge time and regenerates when the counter reaches the
    maximum number of days. The result is therefore the latest date the
    softener will regenerate: it can still regenerate earlier when its
    softening capacity runs out.

    ``recharge_time_seconds`` and ``device_time_seconds`` are seconds since
    local midnight on the device. Using their difference keeps the estimate
    aligned even when the device clock is in a different timezone than HA.
    """
    if recharge_enabled is False:
        return None
    if max_days_between_recharges is None or max_days_between_recharges <= 0:
        return None
    if recharge_time_seconds is None or not 0 <= recharge_time_seconds < SECONDS_PER_DAY:
        return None
    if recharging:
        days_since_last_recharge = 0
    if days_since_last_recharge is None or days_since_last_recharge < 0:
        return None
    if device_time_seconds is None or not 0 <= device_time_seconds < SECONDS_PER_DAY:
        device_time_seconds = now.hour * 3600 + now.minute * 60 + now.second

    seconds_to_schedule = (recharge_time_seconds - device_time_seconds) % SECONDS_PER_DAY
    if seconds_to_schedule == 0:
        seconds_to_schedule = SECONDS_PER_DAY
    base = (now + timedelta(seconds=seconds_to_schedule)).replace(microsecond=0)
    if recharge_time_seconds % 60 == 0:
        # The device clock is reported in whole seconds and may be a couple of
        # seconds off after projecting its age; snap to the programmed minute.
        if base.second >= 30:
            base = base.replace(second=0) + timedelta(minutes=1)
        else:
            base = base.replace(second=0)
    ticks = max(1, max_days_between_recharges - days_since_last_recharge)
    return base + timedelta(days=ticks - 1)


def days_until(target: datetime | None, now: datetime) -> int | None:
    """Return whole days left until ``target`` (rounded up), or None."""
    if target is None:
        return None
    seconds = (target - now).total_seconds()
    if seconds <= 0:
        return 0
    return math.ceil(seconds / SECONDS_PER_DAY)
