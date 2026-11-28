"""Combined climate entity for radiator thermostats and auxiliary heaters."""

from __future__ import annotations

import math

from homeassistant.components.climate import (
    ATTR_TEMPERATURE,
    ClimateEntity,
    ClimateEntityFeature,
)
from homeassistant.components.climate.const import HVACAction, HVACMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN, UnitOfTemperature
from homeassistant.core import Event, HomeAssistant, State, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_platform
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.helpers.storage import Store
from homeassistant.util.unit_conversion import TemperatureConverter

from .const import (
    CONF_AUXILIARY_SWITCHES,
    CONF_CLIMATE_ENTITIES,
    CONF_OVERHEAT_PROTECTION,
    CONF_SOLAR_ENTITY,
    CONF_SOLAR_THRESHOLD,
    CONF_SOLAR_THRESHOLD_BELOW,
    CONF_SOLAR_THRESHOLD_OFF,
    CONF_SOLAR_THRESHOLD_ON,
    CONF_TEMPERATURE_DIFFERENCE,
    DOMAIN,
    PRESETS,
    PRESET_RADIATORS_ONLY,
)
from .logic import (
    average_temperature,
    overheat_lockout_state,
    resolve_solar_thresholds,
    solar_hysteresis_state,
    should_heat_auxiliary,
    temperature_difference_reached,
    temperature_difference_override_active,
)
from .preset_storage import resolve_preset


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: entity_platform.AddEntitiesCallback,
) -> None:
    """Set up the combined climate entity."""
    async_add_entities(
        [
            SolarHeatingClimate(
                entry,
                Store(hass, 1, f"{DOMAIN}_preset_{entry.entry_id}"),
            )
        ]
    )


class SolarHeatingClimate(RestoreEntity, ClimateEntity):
    """A climate entity that combines multiple heating devices."""

    _attr_has_entity_name = True
    _attr_translation_key = "combined_heating"
    _attr_hvac_modes = [HVACMode.OFF, HVACMode.HEAT]
    _attr_preset_modes = PRESETS
    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE | ClimateEntityFeature.PRESET_MODE
    )
    _attr_target_temperature_step = 0.5

    def __init__(self, entry: ConfigEntry, preset_store: Store) -> None:
        """Initialize the combined entity."""
        config = {**entry.data, **entry.options}
        self._thermostats: list[str] = config[CONF_CLIMATE_ENTITIES]
        self._switches: list[str] = config.get(CONF_AUXILIARY_SWITCHES, [])
        self._solar_entity: str | None = config.get(CONF_SOLAR_ENTITY)
        (
            self._solar_threshold_on,
            self._solar_threshold_off,
        ) = resolve_solar_thresholds(
            config.get(CONF_SOLAR_THRESHOLD_ON),
            config.get(CONF_SOLAR_THRESHOLD_OFF),
            config.get(CONF_SOLAR_THRESHOLD),
        )
        self._solar_threshold_below: bool = config.get(
            CONF_SOLAR_THRESHOLD_BELOW, False
        )
        self._temperature_difference: float | None = config.get(
            CONF_TEMPERATURE_DIFFERENCE
        )
        self._overheat_protection_enabled: bool = config.get(
            CONF_OVERHEAT_PROTECTION, False
        )
        self._overheat_lockout = False
        self._preset_store = preset_store
        self._preset = PRESET_RADIATORS_ONLY
        self._solar_available: bool | None = None
        self._requested_target_temperature: float | None = None
        self._requested_hvac_mode: HVACMode | None = None
        self._attr_unique_id = entry.entry_id
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="Solar Heating",
        )

    @property
    def available(self) -> bool:
        """Report availability while at least one thermostat reports a state."""
        return bool(self._available_thermostat_states())

    @property
    def hvac_mode(self) -> HVACMode:
        """Report heat while at least one available thermostat is in heat mode."""
        if self._requested_hvac_mode is not None:
            return self._requested_hvac_mode
        if any(
            state.state == HVACMode.HEAT
            for state in self._available_thermostat_states()
        ):
            return HVACMode.HEAT
        return HVACMode.OFF

    @property
    def hvac_action(self) -> HVACAction:
        """Report whether any available thermostat is actively heating."""
        if self.hvac_mode == HVACMode.OFF:
            return HVACAction.OFF
        if any(
            state.attributes.get("hvac_action") == HVACAction.HEATING
            for state in self._available_thermostat_states()
        ):
            return HVACAction.HEATING
        return HVACAction.IDLE

    @property
    def preset_mode(self) -> str:
        """Return the selected heating strategy."""
        return self._preset

    @property
    def native_temperature_unit(self) -> UnitOfTemperature:
        """Use the Home Assistant installation's temperature unit."""
        return self.hass.config.units.temperature_unit

    @property
    def native_current_temperature(self) -> float | None:
        """Return the mean current temperature from available thermostats."""
        return average_temperature(
            self._temperature_value(state, "current_temperature")
            for state in self._available_thermostat_states()
        )

    @property
    def native_target_temperature(self) -> float | None:
        """Return the mean target temperature or the last requested target."""
        target = average_temperature(
            self._temperature_value(state, "temperature")
            for state in self._available_thermostat_states()
        )
        return (
            target
            if target is not None
            else self._requested_target_temperature
        )

    @property
    def extra_state_attributes(self) -> dict[str, bool]:
        """Expose current, read-only status for dashboards and automations."""
        return {
            "solar_heating_entity": True,
            "solar_availability_configured": self._solar_entity is not None,
            "solar_available": self._is_solar_available(),
            "auxiliary_heating_configured": bool(self._switches),
            "auxiliary_heating_active": any(
                (state := self.hass.states.get(entity_id)) is not None
                and state.state == "on"
                for entity_id in self._switches
            ),
            "temperature_difference_override_active": (
                self._temperature_difference_override_is_active()
            ),
            "overheat_lockout_active": (
                self._overheat_protection_enabled and self._overheat_lockout
            ),
        }

    async def async_added_to_hass(self) -> None:
        """Watch all selected entities and calculate outputs on startup."""
        await super().async_added_to_hass()
        stored_data = await self._preset_store.async_load()
        last_state = await self.async_get_last_state()
        restored_preset = (
            last_state.attributes.get("preset_mode") if last_state is not None else None
        )
        self._preset, migrate_preset = resolve_preset(stored_data, restored_preset)
        if self._overheat_protection_enabled and last_state is not None:
            self._overheat_lockout = (
                last_state.attributes.get("overheat_lockout_active") is True
            )
        if migrate_preset:
            await self._preset_store.async_save({"preset": self._preset})
        if last_state is not None:
            restored_solar = last_state.attributes.get("solar_available")
            if isinstance(restored_solar, bool):
                self._solar_available = restored_solar
            target = last_state.attributes.get("temperature")
            if (
                isinstance(target, (int, float))
                and not isinstance(target, bool)
                and math.isfinite(target)
            ):
                self._requested_target_temperature = float(target)
        tracked_entities = [
            *self._thermostats,
            *self._switches,
            *([self._solar_entity] if self._solar_entity else []),
        ]
        self.async_on_remove(
            async_track_state_change_event(
                self.hass, tracked_entities, self._handle_state_change
            )
        )
        await self._async_update_outputs()

    async def async_set_temperature(self, **kwargs: float) -> None:
        """Set the target temperature on every selected thermostat."""
        temperature = kwargs.get(ATTR_TEMPERATURE)
        if temperature is None:
            raise ValueError("A target temperature is required")
        self._requested_target_temperature = temperature
        await self.hass.services.async_call(
            "climate",
            "set_temperature",
            {ATTR_TEMPERATURE: temperature},
            target={"entity_id": self._thermostats},
            blocking=True,
        )
        await self._async_update_outputs(target_temperature=temperature)
        self.async_write_ha_state()

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Turn all thermostats on for heat or turn the system off."""
        self._requested_hvac_mode = hvac_mode
        try:
            await self.hass.services.async_call(
                "climate",
                "set_hvac_mode",
                {"hvac_mode": hvac_mode},
                target={"entity_id": self._thermostats},
                blocking=True,
            )
        except HomeAssistantError:
            self._requested_hvac_mode = None
            if hvac_mode == HVACMode.OFF:
                await self._set_switches(False)
            raise
        self._clear_requested_hvac_mode_if_applied()
        if hvac_mode == HVACMode.OFF:
            await self._set_switches(False)
        await self._async_update_outputs()
        self.async_write_ha_state()

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        """Change the heating strategy and update auxiliary heaters."""
        if preset_mode not in PRESETS:
            raise ValueError(f"Unsupported heating preset: {preset_mode}")
        await self._preset_store.async_save({"preset": preset_mode})
        self._preset = preset_mode
        await self._async_update_outputs()
        self.async_write_ha_state()

    @callback
    def _handle_state_change(self, event: Event) -> None:
        """Update the combined entity when a selected entity changes."""
        self._clear_requested_hvac_mode_if_applied()
        self.hass.async_create_task(self._async_update_outputs())

    async def _async_update_outputs(
        self, *, target_temperature: float | None = None
    ) -> None:
        """Recalculate whether auxiliary heating is allowed."""
        thermostat_states = self._available_thermostat_states()
        current_temperature = self._to_celsius(self.native_current_temperature)
        if target_temperature is None:
            target_temperature = self.native_target_temperature
        target_temperature = self._to_celsius(target_temperature)
        if self._overheat_protection_enabled:
            self._overheat_lockout = overheat_lockout_state(
                current_temperature,
                target_temperature,
                self._overheat_lockout,
            )
        else:
            self._overheat_lockout = False
        delta_reached = temperature_difference_reached(
            current_temperature,
            target_temperature,
            self._temperature_difference,
        )
        solar_available = self._is_solar_available()
        should_heat = should_heat_auxiliary(
            self._preset,
            heating_enabled=self.hvac_mode == HVACMode.HEAT,
            thermostat_available=bool(thermostat_states),
            heat_demand=any(
                state.attributes.get("hvac_action") == HVACAction.HEATING
                for state in thermostat_states
            ),
            solar_available=solar_available,
            temperature_difference_reached=delta_reached,
            overheat_lockout=self._overheat_lockout,
        )
        await self._set_switches(should_heat)
        self.async_write_ha_state()

    def _temperature_difference_override_is_active(self) -> bool:
        """Check that the configured delta is the current reason for auxiliary heat."""
        if self._overheat_protection_enabled and self._overheat_lockout:
            return False
        thermostat_states = self._available_thermostat_states()
        delta_reached = temperature_difference_reached(
            self._to_celsius(self.native_current_temperature),
            self._to_celsius(self.native_target_temperature),
            self._temperature_difference,
        )
        return temperature_difference_override_active(
            self._preset,
            heating_enabled=self.hvac_mode == HVACMode.HEAT,
            thermostat_available=bool(thermostat_states),
            heat_demand=any(
                state.attributes.get("hvac_action") == HVACAction.HEATING
                for state in thermostat_states
            ),
            solar_available=self._is_solar_available(),
            auxiliary_configured=bool(self._switches),
            difference_configured=self._temperature_difference is not None,
            temperature_difference_reached=delta_reached,
        )

    def _to_celsius(self, temperature: float | None) -> float | None:
        """Convert a Home Assistant temperature to Celsius for threshold checks."""
        if temperature is None:
            return None
        return TemperatureConverter.convert(
            temperature,
            self.native_temperature_unit,
            UnitOfTemperature.CELSIUS,
        )

    async def _set_switches(self, should_be_on: bool) -> None:
        """Set selected switches to the calculated state."""
        domain, service = (
            ("switch", "turn_on") if should_be_on else ("switch", "turn_off")
        )
        entity_ids = [
            entity_id
            for entity_id in self._switches
            if (state := self.hass.states.get(entity_id)) is not None
            and state.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN)
            and (state.state == "on") != should_be_on
        ]
        if entity_ids:
            await self.hass.services.async_call(
                domain,
                service,
                target={"entity_id": entity_ids},
                blocking=True,
            )

    def _is_solar_available(self) -> bool:
        """Read a binary signal or apply hysteresis to a numeric solar sensor."""
        if self._solar_entity is None:
            return False
        is_numeric_sensor = self._solar_entity.split(".", 1)[0] == "sensor"
        state = self.hass.states.get(self._solar_entity)
        if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            if is_numeric_sensor and self._solar_available is not None:
                return self._solar_available
            return False
        if self._solar_entity.split(".", 1)[0] in ("binary_sensor", "input_boolean"):
            return state.state == "on"
        try:
            value = float(state.state)
        except ValueError:
            self._solar_available = False
            return False
        self._solar_available = solar_hysteresis_state(
            value,
            self._solar_threshold_on,
            self._solar_threshold_off,
            self._solar_threshold_below,
            self._solar_available,
        )
        return self._solar_available

    def _available_thermostat_states(self) -> list[State]:
        """Return states for selected thermostats that are currently available."""
        return [
            state
            for entity_id in self._thermostats
            if (state := self.hass.states.get(entity_id)) is not None
            and state.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN)
        ]

    def _clear_requested_hvac_mode_if_applied(self) -> None:
        """Stop using the requested mode once all available thermostats reflect it."""
        if self._requested_hvac_mode is None:
            return
        states = self._available_thermostat_states()
        if not states or (
            len(states) == len(self._thermostats)
            and all(
                state.state == self._requested_hvac_mode for state in states
            )
        ):
            self._requested_hvac_mode = None

    @staticmethod
    def _temperature_value(state: State, attribute: str) -> float | None:
        """Return a finite temperature attribute when one is available."""
        value = state.attributes.get(attribute)
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            return None
        return float(value) if math.isfinite(value) else None
