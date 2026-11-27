"""Heating decisions independent of Home Assistant state handling."""

from collections.abc import Iterable
import math

from .const import PRESET_ALL_HEATERS, PRESET_RADIATORS_ONLY, PRESET_SOLAR_ASSISTED


def average_temperature(values: Iterable[float | None]) -> float | None:
    """Return the average of finite temperature values."""
    valid_values = [
        value
        for value in values
        if isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    ]
    return sum(valid_values) / len(valid_values) if valid_values else None


def temperature_difference_reached(
    current_temperature: float | None,
    target_temperature: float | None,
    difference: float | None,
) -> bool:
    """Check whether the current temperature is strictly below the configured limit."""
    return (
        current_temperature is not None
        and target_temperature is not None
        and difference is not None
        and target_temperature - current_temperature > difference
    )


def temperature_difference_override_active(
    preset: str,
    *,
    heating_enabled: bool,
    thermostat_available: bool,
    heat_demand: bool,
    solar_available: bool,
    auxiliary_configured: bool,
    difference_configured: bool,
    temperature_difference_reached: bool,
) -> bool:
    """Return whether the configured delta is currently enabling auxiliary heat."""
    return (
        preset == PRESET_SOLAR_ASSISTED
        and heating_enabled
        and thermostat_available
        and heat_demand
        and not solar_available
        and auxiliary_configured
        and difference_configured
        and temperature_difference_reached
    )


def solar_threshold_reached(
    value: float, threshold: float | None, activate_below: bool
) -> bool:
    """Compare a solar sensor reading with its configured threshold."""
    if threshold is None or not math.isfinite(value):
        return False
    return value < threshold if activate_below else value >= threshold


def should_heat_auxiliary(
    preset: str,
    *,
    heating_enabled: bool,
    thermostat_available: bool,
    heat_demand: bool,
    solar_available: bool,
    temperature_difference_reached: bool,
) -> bool:
    """Decide whether auxiliary heaters should be on."""
    if not heating_enabled or not thermostat_available:
        return False
    if preset == PRESET_RADIATORS_ONLY:
        return False
    if preset == PRESET_ALL_HEATERS:
        return heat_demand
    if preset == PRESET_SOLAR_ASSISTED:
        return heat_demand and (solar_available or temperature_difference_reached)
    return False
