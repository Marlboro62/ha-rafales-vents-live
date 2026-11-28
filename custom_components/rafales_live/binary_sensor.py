"""Capteur binaire « Alerte vent » : allumé quand le dépassement est confirmé."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import RafalesConfigEntry
from .coordinator import RafalesCoordinator
from .entity import RafalesEntity, short_station, station_attrs
from .logic import SOURCE_LABELS


async def async_setup_entry(
    hass: HomeAssistant, entry: RafalesConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities([WindAlertBinarySensor(entry.runtime_data)])


class WindAlertBinarySensor(RafalesEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.SAFETY

    def __init__(self, coordinator: RafalesCoordinator) -> None:
        super().__init__(coordinator, "alerte")

    @property
    def is_on(self) -> bool:
        return self.coordinator.data.summary.alert

    @property
    def icon(self) -> str:
        return "mdi:weather-windy-variant" if self.is_on else "mdi:weather-windy"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        s = self.coordinator.data.summary
        top = s.exceeding[0] if s.exceeding else None
        return {
            "niveau": s.level,
            "seuil_rafale_kmh": self.coordinator.gust_threshold,
            "seuil_vent_moyen_kmh": self.coordinator.avg_threshold,
            "sources_requises": s.required_sources,
            "sources_en_depassement": sorted(SOURCE_LABELS[x] for x in s.exceeding_sources),
            "nombre_stations_en_depassement": len(s.exceeding),
            "stations_en_depassement": [short_station(n) for n in s.exceeding[:10]],
            "pire_station": station_attrs(top),
        }
