"""Tests for Solar Heating decisions."""

import math
import unittest

from custom_components.solar_heating.const import (
    PRESET_ALL_HEATERS,
    PRESET_RADIATORS_ONLY,
    PRESET_SOLAR_ASSISTED,
)
from custom_components.solar_heating.logic import (
    average_temperature,
    overheat_lockout_state,
    resolve_solar_thresholds,
    solar_hysteresis_state,
    solar_threshold_reached,
    solar_thresholds_in_order,
    should_heat_auxiliary,
    temperature_difference_reached,
    temperature_difference_override_active,
)


class HeatingLogicTests(unittest.TestCase):
    """Test averages and auxiliary heating decisions."""

    def test_average_ignores_missing_and_invalid_values(self) -> None:
        self.assertEqual(average_temperature([20.0, None, 22.0, math.nan]), 21.0)

    def test_average_is_unavailable_without_valid_values(self) -> None:
        self.assertIsNone(average_temperature([None, math.nan]))

    def test_difference_requires_temperature_to_be_strictly_below_limit(self) -> None:
        self.assertTrue(temperature_difference_reached(17.0, 22.0, 3.0))
        self.assertFalse(temperature_difference_reached(19.0, 22.0, 3.0))
        self.assertFalse(temperature_difference_reached(26.0, 22.0, 3.0))
        self.assertFalse(temperature_difference_reached(17.0, 22.0, None))

    def test_overheat_lockout_uses_fixed_hysteresis_boundaries(self) -> None:
        target = 22.0
        self.assertFalse(overheat_lockout_state(22.999, target, False))
        self.assertTrue(overheat_lockout_state(23.0, target, False))
        self.assertTrue(overheat_lockout_state(22.75, target, True))
        self.assertFalse(overheat_lockout_state(22.5, target, True))
        self.assertFalse(overheat_lockout_state(22.75, target, False))
        self.assertTrue(overheat_lockout_state(None, target, True))

    def test_delta_override_is_active_only_when_it_is_the_current_reason(self) -> None:
        active = {
            "heating_enabled": True,
            "thermostat_available": True,
            "heat_demand": True,
            "solar_available": False,
            "auxiliary_configured": True,
            "difference_configured": True,
            "temperature_difference_reached": True,
        }
        self.assertTrue(
            temperature_difference_override_active(PRESET_SOLAR_ASSISTED, **active)
        )
        for condition in (
            "heating_enabled",
            "thermostat_available",
            "heat_demand",
            "auxiliary_configured",
            "difference_configured",
            "temperature_difference_reached",
        ):
            with self.subTest(condition=condition):
                inactive = {**active, condition: False}
                self.assertFalse(
                    temperature_difference_override_active(
                        PRESET_SOLAR_ASSISTED, **inactive
                    )
                )
        self.assertFalse(
            temperature_difference_override_active(
                PRESET_SOLAR_ASSISTED, **{**active, "solar_available": True}
            )
        )
        self.assertFalse(
            temperature_difference_override_active(PRESET_ALL_HEATERS, **active)
        )

    def test_solar_threshold_supports_above_and_below_modes(self) -> None:
        self.assertTrue(solar_threshold_reached(100.0, 80.0, activate_below=False))
        self.assertFalse(solar_threshold_reached(79.0, 80.0, activate_below=False))
        self.assertTrue(solar_threshold_reached(79.0, 80.0, activate_below=True))
        self.assertFalse(solar_threshold_reached(80.0, 80.0, activate_below=True))
        self.assertFalse(solar_threshold_reached(79.0, None, activate_below=True))

    def test_solar_hysteresis_retains_state_between_thresholds(self) -> None:
        # At/above: turn on at 80, turn off at or below 70.
        self.assertFalse(solar_hysteresis_state(75, 80, 70, False, None))
        self.assertTrue(solar_hysteresis_state(80, 80, 70, False, False))
        self.assertTrue(solar_hysteresis_state(75, 80, 70, False, True))
        self.assertFalse(solar_hysteresis_state(70, 80, 70, False, True))
        self.assertFalse(solar_hysteresis_state(69, 80, 70, False, True))

        # Below: turn on below 20, turn off at or above 30.
        self.assertFalse(solar_hysteresis_state(25, 20, 30, True, None))
        self.assertFalse(solar_hysteresis_state(20, 20, 30, True, False))
        self.assertTrue(solar_hysteresis_state(19, 20, 30, True, False))
        self.assertTrue(solar_hysteresis_state(25, 20, 30, True, True))
        self.assertFalse(solar_hysteresis_state(30, 20, 30, True, True))

    def test_solar_hysteresis_exact_off_boundaries(self) -> None:
        # 1500 W on, 1200 W off: an active at/above signal turns off at 1200.
        self.assertTrue(solar_hysteresis_state(1500, 1500, 1200, False, False))
        self.assertTrue(solar_hysteresis_state(1201, 1500, 1200, False, True))
        self.assertFalse(solar_hysteresis_state(1200, 1500, 1200, False, True))

    def test_equal_legacy_threshold_keeps_at_or_above_equality_behavior(self) -> None:
        # Old single-threshold mode was available at equality in at/above mode.
        self.assertTrue(solar_hysteresis_state(80, 80, 80, False, True))
        self.assertTrue(solar_hysteresis_state(80, 80, 80, False, False))
        self.assertFalse(solar_hysteresis_state(80, 80, 80, True, True))

    def test_legacy_solar_threshold_is_used_for_both_edges(self) -> None:
        self.assertEqual(resolve_solar_thresholds(None, None, 80), (80, 80))
        self.assertEqual(resolve_solar_thresholds(90, None, 80), (90, 80))
        self.assertEqual(resolve_solar_thresholds(None, 70, 80), (80, 70))

    def test_solar_threshold_order_matches_activation_direction(self) -> None:
        self.assertTrue(solar_thresholds_in_order(80, 70, False))
        self.assertFalse(solar_thresholds_in_order(80, 90, False))
        self.assertTrue(solar_thresholds_in_order(20, 30, True))
        self.assertFalse(solar_thresholds_in_order(20, 10, True))
        self.assertTrue(solar_thresholds_in_order(80, 80, False))
        self.assertTrue(solar_thresholds_in_order(80, 80, True))

    def test_radiators_only_never_turns_on_auxiliary_heating(self) -> None:
        self.assertFalse(
            self._should_heat(PRESET_RADIATORS_ONLY, heat_demand=True, solar=True)
        )

    def test_solar_mode_needs_solar_and_heat_demand(self) -> None:
        self.assertTrue(
            self._should_heat(PRESET_SOLAR_ASSISTED, heat_demand=True, solar=True)
        )
        self.assertFalse(
            self._should_heat(PRESET_SOLAR_ASSISTED, heat_demand=True, solar=False)
        )

    def test_solar_mode_temperature_difference_only_overrides_solar(self) -> None:
        self.assertTrue(
            self._should_heat(
                PRESET_SOLAR_ASSISTED,
                heat_demand=True,
                solar=False,
                temperature_difference=True,
            )
        )
        self.assertFalse(
            self._should_heat(
                PRESET_SOLAR_ASSISTED,
                heat_demand=False,
                solar=False,
                temperature_difference=True,
            )
        )

    def test_all_heaters_needs_heat_demand_but_not_solar(self) -> None:
        self.assertTrue(
            self._should_heat(PRESET_ALL_HEATERS, heat_demand=True, solar=False)
        )
        self.assertFalse(
            self._should_heat(PRESET_ALL_HEATERS, heat_demand=False, solar=True)
        )

    def test_overheat_lockout_forces_auxiliary_heating_off_in_all_presets(self) -> None:
        for preset in (
            PRESET_SOLAR_ASSISTED,
            PRESET_ALL_HEATERS,
            PRESET_RADIATORS_ONLY,
        ):
            with self.subTest(preset=preset):
                self.assertFalse(
                    self._should_heat(
                        preset,
                        heat_demand=True,
                        solar=True,
                        temperature_difference=True,
                        overheat_lockout=True,
                    )
                )
        self.assertTrue(
            self._should_heat(
                PRESET_SOLAR_ASSISTED,
                heat_demand=True,
                solar=False,
                temperature_difference=True,
            )
        )

    def test_idle_thermostats_keep_auxiliaries_off_even_with_solar_and_delta(self) -> None:
        self.assertFalse(
            self._should_heat(
                PRESET_SOLAR_ASSISTED,
                heat_demand=False,
                solar=True,
                temperature_difference=True,
            )
        )

    def test_auxiliary_heating_stays_off_when_disabled_or_unavailable(self) -> None:
        self.assertFalse(
            self._should_heat(
                PRESET_SOLAR_ASSISTED,
                heating_enabled=False,
                temperature_difference=True,
            )
        )
        self.assertFalse(
            self._should_heat(
                PRESET_SOLAR_ASSISTED,
                thermostat_available=False,
                temperature_difference=True,
            )
        )

    @staticmethod
    def _should_heat(
        preset: str,
        *,
        heat_demand: bool = False,
        solar: bool = False,
        temperature_difference: bool = False,
        heating_enabled: bool = True,
        thermostat_available: bool = True,
        overheat_lockout: bool = False,
    ) -> bool:
        return should_heat_auxiliary(
            preset,
            heating_enabled=heating_enabled,
            thermostat_available=thermostat_available,
            heat_demand=heat_demand,
            solar_available=solar,
            temperature_difference_reached=temperature_difference,
            overheat_lockout=overheat_lockout,
        )


if __name__ == "__main__":
    unittest.main()
