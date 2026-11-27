"""Tests for persisted heating strategy selection."""

import unittest

from custom_components.solar_heating.const import (
    PRESET_ALL_HEATERS,
    PRESET_RADIATORS_ONLY,
    PRESET_SOLAR_ASSISTED,
)
from custom_components.solar_heating.preset_storage import resolve_preset


class PresetStorageTests(unittest.TestCase):
    """Test store validation, fallback, and migration behavior."""

    def test_valid_store_value_takes_precedence(self) -> None:
        for preset in (
            PRESET_RADIATORS_ONLY,
            PRESET_SOLAR_ASSISTED,
            PRESET_ALL_HEATERS,
        ):
            with self.subTest(preset=preset):
                self.assertEqual(
                    resolve_preset({"preset": preset}, PRESET_RADIATORS_ONLY),
                    (preset, False),
                )

    def test_valid_restore_value_is_migrated_when_store_is_missing(self) -> None:
        self.assertEqual(
            resolve_preset(None, PRESET_SOLAR_ASSISTED),
            (PRESET_SOLAR_ASSISTED, True),
        )

    def test_invalid_store_uses_valid_restore_value(self) -> None:
        with self.assertLogs(
            "custom_components.solar_heating.preset_storage", level="WARNING"
        ):
            self.assertEqual(
                resolve_preset({"preset": "invalid"}, PRESET_ALL_HEATERS),
                (PRESET_ALL_HEATERS, True),
            )

    def test_invalid_store_and_restore_use_default(self) -> None:
        with self.assertLogs(
            "custom_components.solar_heating.preset_storage", level="WARNING"
        ):
            self.assertEqual(
                resolve_preset({"preset": "invalid"}, "invalid"),
                (PRESET_RADIATORS_ONLY, False),
            )

    def test_malformed_store_data_is_not_accepted(self) -> None:
        with self.assertLogs(
            "custom_components.solar_heating.preset_storage", level="WARNING"
        ):
            self.assertEqual(
                resolve_preset(["all_heaters"], None),
                (PRESET_RADIATORS_ONLY, False),
            )


if __name__ == "__main__":
    unittest.main()
