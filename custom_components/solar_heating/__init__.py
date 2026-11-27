"""Solar Heating integration."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from homeassistant.config import ConfigType
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

from .const import PLATFORMS


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up the integration and register its Lovelace card module."""
    from homeassistant.components.frontend import add_extra_js_url
    from homeassistant.components.http import StaticPathConfig

    card_path = Path(__file__).parent / "www" / "solar-heating-card.js"
    card_url = "/solar_heating/solar-heating-card.js"
    await hass.http.async_register_static_paths(
        [
            StaticPathConfig(
                url_path=card_url,
                path=str(card_path),
                cache_headers=False,
            )
        ]
    )
    add_extra_js_url(hass, card_url)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up a configured heating group."""
    entry.async_on_unload(entry.add_update_listener(async_reload_entry))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload the integration after its options change."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a configured heating group."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
