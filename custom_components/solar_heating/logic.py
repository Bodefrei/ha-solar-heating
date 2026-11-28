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


def overheat_lockout_state(
    current_temperature: float | None,
    target_temperature: float | None,
    current_state: bool | None,
) -> bool:
    """Apply fixed overheat hysteresis around the target temperature."""
    if (
        current_temperature is None
        or target_temperature is None
        or not math.isfinite(current_temperature)
        or not math.isfinite(target_temperature)
    ):
        return current_state is True
    if current_temperature >= target_temperature + 1.0:
        return True
    if current_temperature <= target_temperature + 0.5:
        return False
    return current_state is True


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


def resolve_solar_thresholds(
    threshold_on: float | None,
    threshold_off: float | None,
    legacy_threshold: float | None,
) -> tuple[float | None, float | None]:
    """Use the old single threshold for both edges when newer values are absent."""
    if threshold_on is None:
        threshold_on = legacy_threshold
    if threshold_off is None:
        threshold_off = legacy_threshold
    return threshold_on, threshold_off


def solar_hysteresis_state(
    value: float,
    threshold_on: float | None,
    threshold_off: float | None,
    activate_below: bool,
    current_state: bool | None,
) -> bool:
    """Apply directional hysteresis, initializing at the turn-on threshold."""
    if threshold_on is None or threshold_off is None or not math.isfinite(value):
        return False
    if activate_below:
        threshold = threshold_off if current_state else threshold_on
        return value < threshold
    if current_state:
        # Preserve the original single-threshold comparison when no deadband
        # was configured; distinct thresholds turn off at the off boundary.
        if threshold_on == threshold_off:
            return value >= threshold_off
        return value > threshold_off
    return value >= threshold_on


def solar_thresholds_in_order(
    threshold_on: float, threshold_off: float, activate_below: bool
) -> bool:
    """Check that the turn-off threshold is on the correct side of turn-on."""
    return (
        threshold_off >= threshold_on
        if activate_below
        else threshold_off <= threshold_on
    )


def should_heat_auxiliary(
    preset: str,
    *,
    heating_enabled: bool,
    thermostat_available: bool,
    heat_demand: bool,
    solar_available: bool,
    temperature_difference_reached: bool,
    overheat_lockout: bool = False,
) -> bool:
    """Decide whether auxiliary heaters should be on."""
    if overheat_lockout or not heating_enabled or not thermostat_available:
        return False
    if preset == PRESET_RADIATORS_ONLY:
        return False
    if preset == PRESET_ALL_HEATERS:
        return heat_demand
    if preset == PRESET_SOLAR_ASSISTED:
        return heat_demand and (solar_available or temperature_difference_reached)
    return False
