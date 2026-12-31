[![hacs_badge](https://img.shields.io/badge/HACS-Custom-41BDF5.svg?style=for-the-badge)](https://github.com/hacs/integration)
[![Validate with HACS](https://img.shields.io/github/actions/workflow/status/figorr/homeassistant-ecowater-softener/validate-hacs.yml?label=Validate%20with%20HACS&style=for-the-badge)](https://github.com/figorr/homeassistant-ecowater-softener/actions)
[![Validate with Hassfest](https://img.shields.io/github/actions/workflow/status/figorr/homeassistant-ecowater-softener/validate-with-hassfest.yml?label=Validate%20with%20Hassfest&style=for-the-badge)](https://github.com/figorr/homeassistant-ecowater-softener/actions)

# Ecowater water softeners integration for Home Assistant

`ecowater_softener` is a _custom component_ for [Home Assistant](https://www.home-assistant.io/). The integration pulls data from your Ecowater water softener through the Ecowater (Ayla) cloud.

## Requirements

- Home Assistant 2026.12 or newer (tested with 2026.12.0).
- An Ecowater account with a Wi-Fi connected softener or filter (`oem_model` starting with `EWS`).
- The `ecowater-softener-test` library, installed automatically by Home Assistant.

## Installation

#### HACS
1. Go to `HACS`
1. Search for `Ecowater Softener` and add it to HACS
1. Restart Home Assistant
1. Go to `Settings > Devices & Services`
1. Click `+ Add Integration`
1. Search for `Ecowater Softener` and follow the configuration instructions

#### Manually
Copy the `custom_components/ecowater_softener` folder into the config folder.

## Configuration

To add an Ecowater water softener, go to `Settings > Devices & Services` in the UI. Then click the `+` button and from the list of integrations select Ecowater Softener. You will then be prompted to enter the username and password for your Ecowater account.

![Ecowater custom component login dialog](images/login.png)

After submitting your account login you will either be prompted to pick a device from your Ecowater account as shown below.

![Ecowater custom component device picker dialog](images/pick_device.png)

Or if you have already added all the devices in your Ecowater account you will recieve this error.

![Ecowater custom component all devices added error dialog](images/no_devices.png)

If the password of the account changes, Home Assistant asks you to reauthenticate the integration instead of failing silently.

## Entities

Entities are created only for the properties your device actually reports, so different models can show a different list. The integration reuses the same unique IDs across updates, so history and customisations survive upgrades.

### Water

| Entity | Unit | Description |
|---|---|---|
| Water Available | gal | Water still available before the next regeneration |
| Water Used Today | gal | Water used today |
| Average Water Used per Day | gal | Recent daily average reported by the device |
| Total Water Used | gal | Total water treated since installation |
| Average Water Used per Weekday | gal | Mean of the seven per-weekday averages (Sunday to Saturday) |
| Remaining Capacity | % | Remaining softening capacity |
| Water Flow | gpm | Current flow |
| Peak Water Flow | gpm | Highest flow recorded (diagnostic) |

### Salt and rock

| Entity | Unit | Description |
|---|---|---|
| Salt Level Percentage | % | Salt level in the tank |
| Days Until Out of Salt | days | Estimate from the device |
| Out of Salt On | date | Estimated date |
| Salt Type | - | NaCl or KCl (diagnostic) |
| Rock Removed | lb | Total hardness removed |
| Rock Removed Daily Average | lb/day | Daily average |
| Rock Removed Since Recharge | lb | Removed since the last regeneration |
| Total Salt Used | lb | Salt used since installation |
| Average Salt per Recharge | lb | Salt per regeneration |

### Regeneration

| Entity | Unit | Description |
|---|---|---|
| Recharge Enabled | - | Whether regeneration is enabled |
| Recharge Status | - | None, Scheduled or Recharging |
| Recharge Time | - | Programmed recharge time of day (e.g. `02:00`) |
| Next Recharge | timestamp | Estimated next regeneration forced by the maximum days setting |
| Days Until Next Recharge | days | Whole days left until the next forced regeneration |
| Recharge Time Remaining | s | Seconds left in the current cycle |
| Valve Position | - | service, fill, brine_slow_rinse, backwash or fast_rinse |
| Last Recharge | date | Date of the last regeneration |
| Days Since Recharge | days | Days since the last regeneration |
| Average Days Between Recharges | days | Average interval |
| Total Recharges | - | Number of regenerations |

### Status

| Entity | Description |
|---|---|
| Status | `online` when the last API call succeeded, `offline` otherwise |
| Last Update | Timestamp of the last successful API call |

### Alerts (binary sensors)

`Low Salt Alert`, `Depletion Alert`, `Excessive Water Use Alert`, `Flow Monitor Alert`, `Service Reminder` and `Error Code Alert`. They are `on` when the device reports the alert.

### Diagnostic entities

`Days in Operation` and `Error Code` are always available. `Maximum Days Between Recharges` is also enabled by default: it is the setting used to estimate **Next Recharge**. The following are created **disabled by default** to keep the device page clean; enable the ones you need from the entity settings (`Settings > Devices & Services > Ecowater > device > entity > Enable`):

- Untreated Water (gal): water that bypassed the softener.
- Hardness (ppm): configured hardness, converted from the whole grains per gallon reported by the API (same conversion as the app).
- Salt Efficiency: grains of hardness removed per pound of salt.
- Efficiency Mode: `efficient`, `auto` or `high_capacity`.
- Average Exhaustion (%): average share of the capacity used when the softener regenerates. 85 % means it regenerates with about 15 % of the capacity left; a lower value means it regenerates earlier (more safety, more salt).
- Power Outage Count, Clock Loss Events, Days Since Last Clock Loss and Longest Power Outage.
- Operating Capacity, Low Salt Threshold, Iron Level, Flow Monitor Minimum Rate, Flow Monitor Trip Time and Service Reminder Interval.

## Services

The integration exposes the device commands as services. They take a device
selector and the selected device must belong to this integration:

| Service | Confirm | Description |
|---|---|---|
| `ecowater_softener.request_update` | no | Ask the device for a fresh set of data. |
| `ecowater_softener.advance_valve` | yes | Advance the valve to the next regeneration step. Only allowed while the valve is in `service`. Can start a regeneration and uses water and salt. |
| `ecowater_softener.reset_water_counter` | yes | Reset the total water counters. |
| `ecowater_softener.reset_peak_flow` | yes | Reset the peak water flow value. |
| `ecowater_softener.reset_error_code` | yes | Clear the stored error code. |

Commands other than `request_update` require `confirm: true`, the device must be
online and a 30 second cooldown applies between commands. Home Assistant does
not confirm service calls by itself, but dashboard cards can ask first:

```yaml
type: button
name: Start regeneration
tap_action:
  action: perform-action
  perform_action: ecowater_softener.advance_valve
  data:
    device_id: YOUR_DEVICE_ID
    confirm: true
  confirmation:
    text: This will start a regeneration. Continue?
```

## Understanding the numbers

- **Next Recharge** is the date reported by the device when it exposes `next_regen_date_time` (also accepted as `next_regen_on_date`); otherwise it is an estimate. The eVOLUTION 500 POWER does not expose the next regeneration date; it reports `days_since_last_regen`, the **Maximum Days Between Recharges** setting and the programmed **Recharge Time** (`regen_time_secs`, seconds since local midnight; `7200` means `02:00`). The device increments the days counter once a day at the recharge time and regenerates when it reaches the maximum. The integration uses those values to calculate when the maximum-days limit will force the next regeneration. The softener can still regenerate earlier when its softening capacity runs out, so treat an estimated **Next Recharge** as the latest date it will regenerate, not a fixed appointment. While a regeneration is running, the next one is calculated after the current cycle. The `source` attribute of the sensor is `device` or `max_days`.
- **Recharge Time** is the programmed time of day, not the duration of the regeneration. The duration observed in a cycle is given by **Recharge Time Remaining** while it runs.
- **Average Water Used per Weekday** is not the average of the last seven days. The device keeps one average per weekday and updates each value once a week, the day after that weekday. It is a usage pattern, so it can differ from **Average Water Used per Day**, which is the recent daily average.
- **Hardness** is converted from the whole grains per gallon reported by the API. The display of the softener sets hardness in steps of 10 ppm: 30 ppm is 1.75 grains per gallon, which the API rounds to 2 (40 ppm also rounds to 2), so the configured value cannot be derived. Home Assistant and the app show `2 x 17.118 = 34.2 ppm`, which is an estimate and not necessarily the value on the display.
- Home Assistant converts gallons and gpm to your unit system, so a metric installation shows litres and litres per minute.

## Data freshness

Some properties (water used today, the device clock and the remaining regeneration time) are only refreshed when the client asks for a frequent update; the EcoWater app does it when it is opened. The integration requests one when those properties are older than 5 minutes and refreshes again 45 seconds later, so they update on every poll: every 10 minutes normally, or every 2 minutes while a regeneration is running.

`Recharge Time Remaining` is a snapshot of the device value at the last refresh, not a live countdown. `Recharge Estimated End` is an estimate (`now + remaining`) that is recalculated on every refresh and can be used for a dashboard countdown.

The complete list of properties the EcoWater API exposes, including those not used by this integration, is documented in the [property catalogue](https://github.com/figorr/ecowater-softener/blob/main/docs/ayla-properties.md).

## Changing Units

To change units select one of the entities and open the more info dialog and click the cog in the top right. This will bring up the settings for the entity. Then select `Unit of Measurement`, and a dropdown will appear where you can select the units you want.

![Entity more info settings dialog](images/change_units.png)

## Troubleshooting

- `Failed to login` during setup: check the email and password in the Ecowater app.
- The device shows `offline`: the last API call failed. Check the Home Assistant log; the integration retries on the next update.
- Data does not change: the cloud only receives new values when the softener reports them. The integration polls every 10 minutes.

## Credits
- [Maxime Princelle](https://github.com/ThePrincelle) - French Translations
- [Bastian](https://github.com/Quotic) - German Translations
- [@figorr](https://github.com/figorr) - Maintenance of this fork, reauth, runtime data, capability-based entities, new sensors and documentation
- [Kyle Johnson](https://github.com/kylejohnson) - Discovering and documenting the Ecowater API
- [Matt Galloway](https://github.com/mattjgalloway) - Sorting manifest.json ordering
- [@Tazmanian79](https://github.com/Tazmanian79) - Updating state class from measurement to total
- [Tom Cassady](https://github.com/heytcass) - Grammar fixes
- [@rewardone](https://github.com/rewardone) for creating [ayla-iot-unofficial](https://github.com/rewardone/ayla-iot-unofficial) which is used to fetch the data
- [Jeff Rescignano](https://github.com/JeffResc) for creating [sharkiq](https://github.com/JeffResc/sharkiq) which [ayla-iot-unofficial](https://github.com/rewardone/ayla-iot-unofficial) is based on.

## License
[MIT](https://choosealicense.com/licenses/mit/)
