"""Rafales Vents Live : vent et rafales mesurés en temps réel en France."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .const import CARD_URL, DOMAIN, VERSION
from .coordinator import RafalesCoordinator

PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR, Platform.GEO_LOCATION]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type RafalesConfigEntry = ConfigEntry[RafalesCoordinator]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Publie la carte Lovelace fournie avec l'intégration."""
    card = Path(__file__).parent / "www" / "rafales-live-card.js"
    await hass.http.async_register_static_paths([StaticPathConfig(CARD_URL, str(card), True)])
    add_extra_js_url(hass, f"{CARD_URL}?v={VERSION}")
    return True


async def async_setup_entry(hass: HomeAssistant, entry: RafalesConfigEntry) -> bool:
    coordinator = RafalesCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: RafalesConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_reload(hass: HomeAssistant, entry: RafalesConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)
