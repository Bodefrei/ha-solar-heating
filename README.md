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

The integration is located in `custom_components/solar_heating/`. Pull requests and pushes are checked with the Home Assistant integration validator (hassfest), the HACS validator, and focused heating-logic tests. Each push to `dev` runs validation and `.github/workflows/release-proposal.yml`: Copilot CLI recommends a SemVer bump and summarizes commit subjects/change metadata, then the workflow closes only its own previous proposal and creates a fresh release-candidate branch and PR targeting `main`. The candidate PR contains both the proposed `manifest.json` version and the visible version marker above; neither `dev` nor `main` is changed by proposal preparation.

Only merging one of these automated release PRs into `main` triggers `.github/workflows/release.yml`. It validates the PR metadata and confirms that the merged manifest and README versions match the proposal, then creates the matching `vX.Y.Z` tag and GitHub Release using the PR's validated notes. It does not commit or push version changes to `main`; the accepted PR itself contains those changes. After successful publication, the workflow merges released `main` back into `dev`. Direct pushes to `main` do not release. Sync commits are marked and ignored by the proposal workflow, and the proposal version always comes from the current `main` manifest. An untagged current manifest is treated as unreleased, so a fresh proposal can recover a merged proposal whose tag was not created. Copilot receives no source files, has read-only tool access, and its output is strictly validated. A manual run from **Actions → Release proposal → Run workflow** can override the suggested bump with `patch`, `minor`, or `major`. Release and proposal runs are serialized separately; main is never force-pushed.

#### GitHub Actions release setup

1. Ensure the repository has a `dev` branch. Create a fine-grained personal access token owned by your personal account (not an organization). In the token's **Account permissions**, grant **Copilot Requests**. This account permission is required for Copilot CLI authentication; repository write permissions on the PAT are separate and are not needed.
2. In **Settings → Secrets and variables → Actions → New repository secret**, add the PAT as `COPILOT_GITHUB_TOKEN`. Do not add the token to repository files or workflow YAML. Copilot CLI uses it only for model requests. If Copilot reports `Authentication failed`, verify the token has **Account > Copilot Requests** enabled and is active.
3. Ensure GitHub Actions is enabled and **Settings → Actions → General → Workflow permissions** permits read/write access for `GITHUB_TOKEN` (subject to any organization policy). Also enable **Allow GitHub Actions to create and approve pull requests** so the proposal workflow can open its PR. Workflows request only the job-specific permissions they need: `contents: write` for candidate branches, version tags/releases, and dev synchronization; `pull-requests: write` only for closing/creating proposal PRs; and `actions: write` only to dispatch a refreshed proposal after synchronization.
4. Keep normal PR protection on `main`; no bot bypass or direct branch-write exception is needed there because release version changes arrive in the merged PR. If rulesets protect `dev`, allow `github-actions[bot]` to update `dev` for the post-release synchronization merge. Ensure the bot can create the workflow's unique `automation/solar-heating-release-*` candidate branches; add a narrowly scoped ruleset exception for that prefix only if branch rules otherwise block them. If tag protection or a tag ruleset covers `v*`, allow the Actions bot to create those tags. Do not grant the bot a general `main` branch bypass. Without required permissions, branch/ruleset exceptions, or the tag allowance, the workflow fails visibly rather than force-pushing or overwriting branch history.

The repository currently starts from manifest version `0.1.0` and has no release tags. The first `dev` push proposes a version based on `0.1.0`; the version is added only to the candidate branch, and accepting that PR is what updates the manifest/README and enables release publication. The workflow also allows a proposal when the `dev` and `main` trees are otherwise identical but the current manifest version has not yet been tagged. After a successful release, the workflow merges `main` back into `dev` to keep the manifest and README baseline current. No release occurs until an automated proposal PR is merged.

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
