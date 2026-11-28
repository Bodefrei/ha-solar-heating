# Solar Heating

<!-- solar-heating-version -->
**Integration version:** `0.4.0`

A Home Assistant custom integration for combining climate entities and auxiliary heating devices into one controllable heating setup.

> **Development status:** The integration can create a combined heating entity and control selected radiator thermostats and auxiliary switches. It is an initial implementation and has not yet been validated in a live Home Assistant installation.

## Features

- Combine one or more radiator thermostats into a single climate entity.
- Optionally include auxiliary heaters controlled by switches.
- Select radiator-only, solar-assisted, or all-heaters operation using climate presets.
- Configure solar availability with a binary entity or a numeric sensor and directional on/off thresholds with hysteresis.
- Optionally allow solar-assisted auxiliary heating when the average temperature is more than a configured Celsius difference below the target.
- Optionally protect against overheating by locking out auxiliary heaters with fixed temperature hysteresis.
- Use the average of valid current temperatures and ignore unavailable thermostats while at least one thermostat remains available.
- Provide the setup flow and climate entity in English and German.

## Installation

Once a release is available, add this repository to HACS as a custom integration:

[![Open Solar Heating in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Bodefrei&repository=ha-solar-heating&category=integration)

1. In Home Assistant, open **HACS** and choose **Integrations**.
2. Open the custom repositories menu and add `https://github.com/Bodefrei/ha-solar-heating` with category **Integration**.
3. Install **Solar Heating** and restart Home Assistant.

After installation, add **Solar Heating** from **Settings → Devices & services → Add integration**. Select the climate entities, optional heater switches, and (optionally) a solar signal. Numeric sensors use separate turn-on and turn-off thresholds in the sensor's unit. Choose whether solar availability turns on below the on threshold or at/above it; the off threshold must be ordered in the same direction. Between the thresholds, the previous availability state is retained, including across Home Assistant restarts. An old single-threshold configuration is treated as equal on/off thresholds, preserving its behavior. Binary sensors and input booleans remain simple on/off signals and do not use thresholds. A Home Assistant template binary sensor can be selected as a dynamic solar signal.

[![Add Solar Heating to Home Assistant](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=solar_heating)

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

An optional `name` overrides either card's title. Existing YAML configurations for `custom:solar-heating-card` containing `size: compact`, `size: normal`, or `size: large` remain valid; the legacy option is ignored, and the large thermostat card's behavior is unchanged. For both variants, the preset icon is gray for **Radiators only**, green for **Solar assisted**, and blue for **All heaters**. The solar icon is gold when solar is available and gray otherwise or when unconfigured. The auxiliary-heater icon is gray when off, gold when active for another reason, and red when the temperature-difference override is the current reason. During an active overheat lockout, it changes to an amber thermometer warning and its tooltip/accessibility label identifies the lockout. Localized tooltips and accessible labels are provided in English and German.

The integration serves and registers this module at `/solar_heating/solar-heating-card.js`; no separate card download, dashboard resource entry, or frontend build is required.

## Localization

Repository documentation and source code are written in English. The setup flow, combined climate entity, and card/editor labels are available in English and German.

## Heating behavior

- The combined climate entity supports **Heat** and **Off**. Its target temperature is sent to every selected thermostat.
- Its current temperature is the average of valid current temperatures from available thermostats.
- Presets are **Radiators only**, **Solar assisted**, and **All heaters**.
- The selected heating strategy preset is retained across Home Assistant restarts.
- Auxiliary switches turn on in **All heaters** when at least one available thermostat reports `hvac_action: heating`.
- In **Solar assisted**, auxiliary switches turn on when solar is available and a thermostat requests heat. The optional temperature-difference setting (A) can override the solar-availability requirement when the average current temperature is more than that amount below the target; at least one available thermostat must still report `hvac_action: heating`. The setting never creates heat demand by itself, and all-idle thermostats keep auxiliary switches off.
- Optional overheat protection (B) is off by default. When enabled, it locks out auxiliary switches in both **Solar assisted** and **All heaters** when the average current temperature reaches at least 1.0 °C above the target. The lockout remains active through the deadband and clears at or below 0.5 °C above target. These fixed thresholds use Celsius after converting Home Assistant temperatures. The lockout state is restored after restart; while active it forces switches off even if a thermostat continues to report heating. **Radiators only** continues to keep auxiliary switches off.
- Auxiliary switches turn off when the heating group is off or no selected thermostat is available. Unavailable thermostats are ignored while calculating averages and heating demand.
- Thermostats must support heating and expose the `hvac_action` attribute. The setup flow reports thermostats that do not meet these requirements.

## Development

The integration is located in `custom_components/solar_heating/`. Pull requests and pushes are checked with the Home Assistant integration validator (hassfest), the HACS validator, and focused heating-logic tests.

A human push to `dev` runs `.github/workflows/release.yml`. It calculates the next version from the manifest on `main` (never from an earlier development bump), asks Copilot CLI to recommend a SemVer bump and write concise, plain-English user notes, and validates that response. Copilot receives only commit subjects and changed-area counts, not source files, and runs with read-only tools. The workflow updates the version, `CHANGELOG.md`, and the README version on `dev` in one bot commit when needed, then creates or refreshes the single pull request from `dev` to `main`. Its own preparation commit is ignored as a trigger; a later human push recalculates the proposal against the then-current `main`.

Merge the release pull request to publish the version already recorded in its manifest. The same workflow tags that exact `main` version and publishes the matching changelog bullets as the GitHub Release notes, which are also used as HACS update notes; it does not calculate or apply a second version bump on `main`. It then merges the released `main` history back into `dev` using a normal, non-forced merge so later PR comparisons start from the released tree. If that merge conflicts or either branch advances during the sync, the workflow fails without pushing; resolve the conflict or retry after the branch update, then rerun the workflow. Concurrent runs are serialized. A push with no unreleased human changes does not update the pull request.

For a squash-friendly history, configure the repository to allow squash merging and, if desired, disable merge commits and rebase merging. Merge-method policy is a GitHub repository setting and cannot be enforced by files checked into this repository.

#### GitHub Actions release setup

1. In GitHub, create a fine-grained personal access token owned by your personal account (not an organization) with the **Copilot Requests** account permission. It does not need repository contents/write access.
2. In **Settings → Secrets and variables → Actions → New repository secret**, add it as `COPILOT_GITHUB_TOKEN`. Do not add the token to repository files or workflow YAML. Copilot CLI uses this token only for its model request.
3. Ensure GitHub Actions is enabled, `GITHUB_TOKEN` has read/write access if repository or organization policy requires it, and **Allow GitHub Actions to create and approve pull requests** is enabled in the Actions settings. The development job requests `contents: write` and `pull-requests: write` so it can commit the generated files to `dev` and update the release PR. The main job requests only `contents: write` to push the release tag and publish the GitHub Release. If a ruleset protects `dev` or release tags, allow the workflow to update `dev` and create `vX.Y.Z` tags. The workflow does not write to `main`.

The checked-in manifest is the version baseline until the first release tag is created. After that, the latest stable tag must match the manifest on `main`; inconsistencies stop automation rather than risking a duplicate or skipped release. The release workflow never creates development branches.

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
