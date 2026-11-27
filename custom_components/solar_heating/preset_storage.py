"""Helpers for restoring the selected heating strategy."""

import logging

from .const import PRESETS, PRESET_RADIATORS_ONLY

_LOGGER = logging.getLogger(__name__)


def resolve_preset(
    stored_data: object, restored_preset: object
) -> tuple[str, bool]:
    """Choose a valid stored or restored preset and whether to migrate it."""
    if stored_data is not None:
        if isinstance(stored_data, dict):
            stored_preset = stored_data.get("preset")
            if isinstance(stored_preset, str) and stored_preset in PRESETS:
                return stored_preset, False
        _LOGGER.warning("Ignoring malformed persisted Solar Heating preset")

    if isinstance(restored_preset, str) and restored_preset in PRESETS:
        return restored_preset, True
    return PRESET_RADIATORS_ONLY, False
