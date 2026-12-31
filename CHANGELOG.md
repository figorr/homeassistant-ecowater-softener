# Changelog

All notable changes to this project are documented here. The integration
follows semantic versioning, and HACS installs the published GitHub releases.

## [4.7.0] - 2026-12-31

### Added

- `Recharge Time` sensor with the programmed recharge time of day
  (`regen_time_secs`, seconds since local midnight; `7200` = 02:00).
- `Next Recharge` timestamp sensor and `Days Until Next Recharge` sensor,
  estimated from the days since the last regeneration, the maximum days between
  recharges and the programmed recharge time. The API does not expose the next
  regeneration date; the estimate is the latest date the maximum-days limit
  will force a regeneration, so the device can still regenerate earlier.
- `Next Recharge` exposes the inputs of the estimate as attributes
  (`recharge_time`, `max_days_between_recharges`, `days_since_last_recharge`,
  `days_until` and `source`).
- Models that expose `next_regen_date_time` (or `next_regen_on_date`) are
  supported directly: `Next Recharge` and `Days Until Next Recharge` use the
  device value (`source: device`) and fall back to the maximum-days estimate
  when it is missing or cannot be parsed (`source: max_days`).

### Changed

- Requires `ecowater-softener-test==2.8.0`, which exposes the programmed
  recharge time and the device clock.
- `Maximum Days Between Recharges` is now enabled by default; existing
  entries where it was disabled by the integration are migrated on upgrade.
  A sensor disabled by the user on purpose is left untouched.

## [4.6.1] - 2026-12-11

### Changed

- Peak water flow and salt type are now diagnostic entities.
- Renamed "Regeneration Time Remaining" to "Recharge Time Remaining" and
  "Regeneration Ends At" to "Recharge Estimated End", which is no longer a
  diagnostic entity, so the recharge entities are grouped together.

## [4.6.0] - 2026-12-11

### Added

- `Regeneration Ends At` timestamp sensor, estimated from the remaining
  regeneration time and recalculated on every refresh.
- Adaptive polling: every 2 minutes while a regeneration is running instead of
  10.
- Frequent data refresh: when the daily usage or the device clock is older than
  5 minutes, the integration asks the device for a frequent update and
  refreshes again 45 seconds later.

### Changed

- Requires `ecowater-softener-test==2.7.0`.
- Hardness documentation explains that the ppm value is an estimate: the API
  only reports whole grains per gallon.

## [4.5.2] - 2026-12-10

### Fixed

- `advance_valve` is refused unless the valve is in the `service` position, so
  a command from Home Assistant cannot skip regeneration phases.

## [4.5.1] - 2026-12-10

### Fixed

- Services now take a `device_id` field with a device selector, as required by
  hassfest: device filters on `target` are not supported.
- Added `CONFIG_SCHEMA` (`config_entry_only_config_schema`) so hassfest no
  longer warns about `async_setup`.

## [4.5.0] - 2026-12-10

### Added

- Services `request_update`, `advance_valve`, `reset_water_counter`,
  `reset_peak_flow` and `reset_error_code`, targeting the device. Write
  commands require `confirm: true`, the device must be online and a 30 second
  cooldown applies between commands.
- Requires `ecowater-softener-test==2.6.0`.

## [4.4.2] - 2026-12-10

### Changed

- The weekly sensor key is now `weekday_average_use` instead of the misleading
  `avg_daily_use_7d`. Existing installations are migrated on startup: the
  registry entry keeps its entity ID, history and customisations.
- Requires `ecowater-softener-test==2.5.0`.

### Added

- This changelog.

## [4.4.1] - 2026-12-10

### Added

- Diagnostic sensors, disabled by default: hardness in ppm, salt efficiency,
  efficiency mode, average exhaustion and untreated water.

### Changed

- The weekly sensor is displayed as "Average Water Used per Weekday", after
  confirming that the API stores one value per weekday (Sunday to Saturday).

### Fixed

- The weekly sensor used `measurement` with the `water` device class, which
  Home Assistant logs as invalid.
- README rewritten with the full entity reference.

## [4.4.0] - 2026-12-09

### Added

- Weekly average water sensor.
- Diagnostic sensors, disabled by default: power outage count, clock loss
  events, days since the last clock loss, longest outage, operating capacity,
  maximum days between recharges, low salt threshold, iron level, flow monitor
  minimum rate and trip time, and service reminder interval.

## [4.3.0] - 2026-12-09

### Added

- 12 new sensors: total water used, remaining capacity, peak water flow, valve
  position, regeneration time remaining, rock removed since recharge, average
  days between recharges, average salt per recharge, total salt used, total
  recharges, days in operation and error code.
- `binary_sensor` platform with the six device alerts.
- Shared entity base class for the device info and stable unique IDs.
- Brand assets and the `water.water_treatment` category.

### Changed

- The `logo@2x` brand asset is normalised to 1024x512.

## [4.2.2] - 2026-12-09

### Added

- Brand assets and the `water.water_treatment` category in the manifest.

### Fixed

- Manifest keys sorted alphabetically, as required by hassfest.

## [4.2.1] - 2026-12-09

### Added

- Reauthentication flow and `ConfigEntryAuthFailed` handling.

### Changed

- Coordinator stored in `entry.runtime_data`; unload unloads the platforms and
  shuts the coordinator down.
- Entities are created only for the properties the device reports.
- Unique ID based on the device serial, with migration for existing entries.
- Manifest `codeowners`, `documentation` and `issue_tracker` point to this fork.

### Fixed

- `DeviceInfo` is built as a dataclass, as required by Home Assistant 2026.12.
- Removed the unused `dateformat` option from the config flow and translations.
