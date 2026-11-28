"""Base commune des entités Rafales Vents Live."""

from __future__ import annotations

from typing import Any

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import RafalesCoordinator
from .logic import SOURCE_LABELS, NearbyObservation

ATTRIBUTION = "Données : Météo-France, Infoclimat, OpenWindMap, FFVL"


class RafalesEntity(CoordinatorEntity[RafalesCoordinator]):
    _attr_has_entity_name = True
    _attr_attribution = ATTRIBUTION

    def __init__(self, coordinator: RafalesCoordinator, key: str) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="Rafales Vents Live",
            model="Agrégateur de stations vent",
            entry_type=DeviceEntryType.SERVICE,
        )


def station_attrs(near: NearbyObservation | None) -> dict[str, Any]:
    if near is None:
        return {}
    obs = near.obs
    return {
        "station": obs.name,
        "source": SOURCE_LABELS.get(obs.source, obs.source),
        "distance_km": near.distance_km,
        "vent_moyen_kmh": obs.wind_avg,
        "rafale_kmh": obs.wind_gust,
        "direction_deg": obs.direction,
        "mesure_utc": obs.time.isoformat() if obs.time else None,
        "latitude": obs.latitude,
        "longitude": obs.longitude,
    }


def short_station(near: NearbyObservation) -> dict[str, Any]:
    obs = near.obs
    return {
        "station": obs.name,
        "source": SOURCE_LABELS.get(obs.source, obs.source),
        "distance_km": near.distance_km,
        "vent_moyen_kmh": obs.wind_avg,
        "rafale_kmh": obs.wind_gust,
    }
