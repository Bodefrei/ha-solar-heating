# Solar Heating

A Home Assistant custom integration for combining climate entities and auxiliary heating devices into one controllable heating setup.

> **Development status:** The integration can create a combined heating entity and control selected radiator thermostats and auxiliary switches. It is an initial implementation and has not yet been validated in a live Home Assistant installation.

## Features

- Combine one or more radiator thermostats into a single climate entity.
- Optionally include auxiliary heaters controlled by switches.
- Select radiator-only, solar-assisted, or all-heaters operation using climate presets.
- Configure solar availability with a binary entity or a power sensor and threshold.
- Optionally allow solar-assisted auxiliary heating when the average temperature is more than a configured Celsius difference below the target.
- Use the average of valid current temperatures and ignore unavailable thermostats while at least one thermostat remains available.
- Provide the setup flow and climate entity in English and German.

## Installation

Once a release is available, add this repository to HACS as a custom integration:

1. In Home Assistant, open **HACS** and choose **Integrations**.
2. Open the custom repositories menu and add `https://github.com/Bodefrei/ha-solar-heating` with category **Integration**.
3. Install **Solar Heating** and restart Home Assistant.

After installation, add **Solar Heating** from **Settings → Devices & services → Add integration**. Select the climate entities, optional heater switches, and (optionally) a solar signal. Numeric sensors need a threshold in the same unit reported by the sensor; you can choose whether solar availability is active below or at/above that threshold. Binary sensors and input booleans are used as on/off signals and do not need a threshold. A Home Assistant template binary sensor can be selected as a dynamic solar signal.

## Localization

Repository documentation and source code are written in English. The setup flow and combined climate entity are available in English and German.

## Heating behavior

- The combined climate entity supports **Heat** and **Off**. Its target temperature is sent to every selected thermostat.
- Its current temperature is the average of valid current temperatures from available thermostats.
- Presets are **Radiators only**, **Solar assisted**, and **All heaters**.
- Auxiliary switches turn on in **All heaters** when at least one available thermostat reports `hvac_action: heating`.
- In **Solar assisted**, auxiliary switches turn on when solar is available and a thermostat requests heat. An optional temperature-difference setting can override the solar-availability requirement when the average current temperature is more than that amount below the target; a thermostat must still request heat.
- Auxiliary switches turn off when the heating group is off or no selected thermostat is available. Unavailable thermostats are ignored while calculating averages and heating demand.
- Thermostats must support heating and expose the `hvac_action` attribute. The setup flow reports thermostats that do not meet these requirements.

## Development

The integration is located in `custom_components/solar_heating/`. Pull requests and pushes are checked with the Home Assistant integration validator (hassfest), the HACS validator, and focused heating-logic tests.

### Local Home Assistant container

The local Home Assistant configuration and runtime data live in `.ha-test/config/`, which is ignored by Git. The PowerShell start and stop scripts are kept in `.ha-test/`. The start script mounts the integration source directly, so source changes are available without copying the integration again. If you want to preserve settings from the previous test container, copy its configuration into `.ha-test/config/` from the repository root:

```powershell
$repo = (Get-Location).Path
$config = Join-Path $repo ".ha-test\config"
$oldConfig = Join-Path $env:USERPROFILE "ha-solar-test\config"

New-Item -ItemType Directory -Force $config | Out-Null
Copy-Item -Path "$oldConfig\*" -Destination $config -Recurse -Force
```

Start and stop the container with `.\.ha-test\start.cmd` and `.\.ha-test\stop.cmd`. If the start script finds an existing container without the repository mount, it recreates the test container using `.ha-test/config/` and the current integration source. The stop script removes only the container; `.ha-test/config/` remains untouched. Migration from the old config is optional.
