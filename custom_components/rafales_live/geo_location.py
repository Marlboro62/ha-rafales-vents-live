"""Un point sur la carte par station proche (source de carte : `rafales_live`)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.geo_location import GeolocationEvent
from homeassistant.const import UnitOfLength
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import RafalesConfigEntry
from .const import DOMAIN
from .coordinator import RafalesCoordinator
from .entity import ATTRIBUTION
from .logic import SOURCE_LABELS, NearbyObservation


async def async_setup_entry(
    hass: HomeAssistant, entry: RafalesConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    known: set[str] = set()

    @callback
    def _add_new() -> None:
        new = []
        for near in coordinator.data.summary.nearby:
            uid = near.obs.uid
            if uid not in known:
                known.add(uid)
                new.append(StationLocation(coordinator, uid))
        if new:
            async_add_entities(new)

    _add_new()
    entry.async_on_unload(coordinator.async_add_listener(_add_new))


class StationLocation(CoordinatorEntity[RafalesCoordinator], GeolocationEvent):
    """Station de mesure. Indisponible quand elle sort du rayon ou ne répond plus."""

    _attr_should_poll = False
    _attr_attribution = ATTRIBUTION
    _attr_unit_of_measurement = UnitOfLength.KILOMETERS

    def __init__(self, coordinator: RafalesCoordinator, uid: str) -> None:
        super().__init__(coordinator)
        self._uid = uid
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_{uid}"
        near = self._near
        if near is not None:
            label = SOURCE_LABELS.get(near.obs.source, near.obs.source)
            self._attr_name = f"{near.obs.name} ({label})"

    @property
    def _near(self) -> NearbyObservation | None:
        if not self.coordinator.data:
            return None
        for near in self.coordinator.data.summary.nearby:
            if near.obs.uid == self._uid:
                return near
        return None

    @property
    def source(self) -> str:
        return DOMAIN

    @property
    def available(self) -> bool:
        return super().available and self._near is not None

    @property
    def distance(self) -> float | None:
        near = self._near
        return near.distance_km if near else None

    @property
    def latitude(self) -> float | None:
        near = self._near
        return near.obs.latitude if near else None

    @property
    def longitude(self) -> float | None:
        near = self._near
        return near.obs.longitude if near else None

    @property
    def icon(self) -> str:
        near = self._near
        if near is None:
            return "mdi:map-marker-off"
        summary = self.coordinator.data.summary
        return "mdi:alert-circle" if near in summary.exceeding else "mdi:weather-windy"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        near = self._near
        if near is None:
            return {}
        obs = near.obs
        values = [v for v in (obs.wind_gust, obs.wind_avg) if v is not None]
        return {
            # Valeur courte pour l'étiquette de la carte (label_mode: attribute) :
            # la rafale, ou le vent moyen pour les stations sans rafale (Météo-France).
            "vent_max_kmh": round(max(values)) if values else None,
            "source_mesure": SOURCE_LABELS.get(obs.source, obs.source),
            "vent_moyen_kmh": obs.wind_avg,
            "rafale_kmh": obs.wind_gust,
            "direction_deg": obs.direction,
            "mesure_utc": obs.time.isoformat() if obs.time else None,
            "en_depassement": near in self.coordinator.data.summary.exceeding,
        }
