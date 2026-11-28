# Solar Heating

<!-- solar-heating-version -->
**Integration version:** `0.2.0`

A Home Assistant custom integration for combining climate entities and auxiliary heating devices into one controllable heating setup.

> **Development status:** The integration can create a combined heating entity and control selected radiator thermostats and auxiliary switches. It is an initial implementation and has not yet been validated in a live Home Assistant installation.

## Features

- Combine one or more radiator thermostats into a single climate entity.
- Optionally include auxiliary heaters controlled by switches.
- Select radiator-only, solar-assisted, or all-heaters operation using climate presets.
- Configure solar availability with a binary entity or a numeric sensor and directional on/off thresholds with hysteresis.
- Optionally allow solar-assisted auxiliary heating when the average temperature is more than a configured Celsius difference below the target.
- Use the average of valid current temperatures and ignore unavailable thermostats while at least one thermostat remains available.
- Provide the setup flow and climate entity in English and German.

## Installation

Once a release is available, add this repository to HACS as a custom integration:

1. In Home Assistant, open **HACS** and choose **Integrations**.
2. Open the custom repositories menu and add `https://github.com/Bodefrei/ha-solar-heating` with category **Integration**.
3. Install **Solar Heating** and restart Home Assistant.

After installation, add **Solar Heating** from **Settings → Devices & services → Add integration**. Select the climate entities, optional heater switches, and (optionally) a solar signal. Numeric sensors use separate turn-on and turn-off thresholds in the sensor's unit. Choose whether solar availability turns on below the on threshold or at/above it; the off threshold must be ordered in the same direction. Between the thresholds, the previous availability state is retained, including across Home Assistant restarts. An old single-threshold configuration is treated as equal on/off thresholds, preserving its behavior. Binary sensors and input booleans remain simple on/off signals and do not use thresholds. A Home Assistant template binary sensor can be selected as a dynamic solar signal.

### Lovelace cards

The integration automatically loads its custom cards in Home Assistant's frontend. After setting up the integration, reload the dashboard and choose either **Solar Heating Thermostat** or **Solar Heating Tile** from the card picker. Both variants are suggested when selecting a combined Solar Heating climate entity, and each suggestion selects that entity automatically. Both variants share a visual editor where you can select the climate entity and optionally set a card title; the entity selector is restricted to climate entities.

**Solar Heating Thermostat** uses Home Assistant's native thermostat card for the temperature dial, current temperature, heating/idle status, and target controls. The selected heating preset, solar availability, and auxiliary-heater status appear as colored icons inside the dial.

**Solar Heating Tile** is a compact alternative based on Home Assistant's native Tile card. It shows the selected preset, solar-availability, and auxiliary-heater status icons side by side to the right of the title/state, and uses the built-in target-temperature buttons along the bottom of the tile.

Manual YAML configuration is also supported; use the actual combined climate entity ID created for your heating group:

```yaml
type: custom:solar-heating-card
entity: climate.solar_heating
```

To use the compact variant instead, set the card type to `custom:solar-heating-tile`:

```yaml
type: custom:solar-heating-tile
entity: climate.solar_heating
```

An optional `name` overrides either card's title. Existing YAML configurations for `custom:solar-heating-card` containing `size: compact`, `size: normal`, or `size: large` remain valid; the legacy option is ignored, and the large thermostat card's behavior is unchanged. For both variants, the preset icon is gray for **Radiators only**, green for **Solar assisted**, and blue for **All heaters**. The solar icon is gold when solar is available and gray otherwise or when unconfigured. The auxiliary-heater icon is gray when off, gold when active for another reason, and red when the temperature-difference override is the current reason. Localized tooltips and accessible labels are provided in English and German.

The integration serves and registers this module at `/solar_heating/solar-heating-card.js`; no separate card download, dashboard resource entry, or frontend build is required.

## Localization

Repository documentation and source code are written in English. The setup flow, combined climate entity, and card/editor labels are available in English and German.

## Heating behavior

- The combined climate entity supports **Heat** and **Off**. Its target temperature is sent to every selected thermostat.
- Its current temperature is the average of valid current temperatures from available thermostats.
- Presets are **Radiators only**, **Solar assisted**, and **All heaters**.
- The selected heating strategy preset is retained across Home Assistant restarts.
- Auxiliary switches turn on in **All heaters** when at least one available thermostat reports `hvac_action: heating`.
- In **Solar assisted**, auxiliary switches turn on when solar is available and a thermostat requests heat. An optional temperature-difference setting can override the solar-availability requirement when the average current temperature is more than that amount below the target; a thermostat must still request heat.
- Auxiliary switches turn off when the heating group is off or no selected thermostat is available. Unavailable thermostats are ignored while calculating averages and heating demand.
- Thermostats must support heating and expose the `hvac_action` attribute. The setup flow reports thermostats that do not meet these requirements.

## Development

The integration is located in `custom_components/solar_heating/`. Pull requests and pushes are checked with the Home Assistant integration validator (hassfest), the HACS validator, and focused heating-logic tests. Development branch pushes (including `dev`) only run validation. Merging or pushing to `main` runs `.github/workflows/release.yml`, which asks Copilot CLI to recommend a SemVer bump and summarize commit subjects/change metadata, updates `manifest.json`, pushes a matching `vX.Y.Z` tag, and publishes a GitHub Release. Copilot receives no source files and is restricted to read-only tools; its output is validated before use. A manual run from **Actions → Release → Run workflow** can override the suggested bump with `patch`, `minor`, or `major`. Concurrent runs are serialized; a run with no unreleased commits does nothing.

#### GitHub Actions release setup

1. In GitHub, create a fine-grained personal access token owned by your personal account (not an organization) with the **Copilot Requests** account permission. It does not need repository contents/write access.
2. In **Settings → Secrets and variables → Actions → New repository secret**, add it as `COPILOT_GITHUB_TOKEN`. Do not add the token to repository files or workflow YAML. Copilot CLI uses this token only for its model request.
3. Ensure GitHub Actions is enabled for the repository and, under **Settings → Actions → General → Workflow permissions**, allow read/write access for `GITHUB_TOKEN` if repository or organization policy requires this setting. The release job requests only `contents: write`, which it needs to commit the manifest version, push the tag, and publish the release. If a ruleset protects `main`, allow GitHub Actions to update it; otherwise its version commit and tag push will be rejected. No broader workflow token permissions are needed.

The repository currently starts from manifest version `0.1.0` and has no release tags. On the first eligible `main` push, `0.1.0` is treated as the SemVer baseline, the AI-selected (or manually overridden) bump creates the next version, and release notes summarize available commit subjects. The workflow never creates or pushes development branches.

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
