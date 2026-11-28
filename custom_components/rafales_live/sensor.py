"""Capteurs : rafale max, vent moyen max, direction, niveau d'alerte, stations."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import DEGREE, EntityCategory, UnitOfSpeed
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import RafalesConfigEntry
from .coordinator import RafalesCoordinator
from .entity import RafalesEntity, short_station, station_attrs
from .logic import LEVELS, SOURCE_LABELS, SOURCE_METEOFRANCE


async def async_setup_entry(
    hass: HomeAssistant, entry: RafalesConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    entities: list[SensorEntity] = [
        GustMaxSensor(coordinator),
        AvgMaxSensor(coordinator),
        DirectionSensor(coordinator),
        LevelSensor(coordinator),
        StationsSensor(coordinator),
    ]
    # Pas de capteur de rafale Météo-France : son open data ne fournit que le vent moyen.
    entities += [
        SourceGustSensor(coordinator, source)
        for source, enabled in coordinator.enabled_sources().items()
        if enabled and source != SOURCE_METEOFRANCE
    ]
    async_add_entities(entities)


class _WindSensor(RafalesEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.WIND_SPEED
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfSpeed.KILOMETERS_PER_HOUR
    _attr_suggested_display_precision = 0


class GustMaxSensor(_WindSensor):
    _attr_icon = "mdi:weather-windy-variant"

    def __init__(self, coordinator: RafalesCoordinator) -> None:
        super().__init__(coordinator, "rafale_max")

    @property
    def native_value(self) -> float | None:
        near = self.coordinator.data.summary.max_gust
        return near.obs.wind_gust if near else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return station_attrs(self.coordinator.data.summary.max_gust)


class AvgMaxSensor(_WindSensor):
    _attr_icon = "mdi:weather-windy"

    def __init__(self, coordinator: RafalesCoordinator) -> None:
        super().__init__(coordinator, "vent_moyen_max")

    @property
    def native_value(self) -> float | None:
        near = self.coordinator.data.summary.max_avg
        return near.obs.wind_avg if near else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return station_attrs(self.coordinator.data.summary.max_avg)


class DirectionSensor(RafalesEntity, SensorEntity):
    """Direction du vent : plus forte rafale, sinon plus fort vent moyen, sinon station la plus proche."""

    _attr_icon = "mdi:compass-outline"
    _attr_native_unit_of_measurement = DEGREE
    _attr_state_class = SensorStateClass.MEASUREMENT_ANGLE if hasattr(
        SensorStateClass, "MEASUREMENT_ANGLE"
    ) else None
    _attr_suggested_display_precision = 0

    def __init__(self, coordinator: RafalesCoordinator) -> None:
        super().__init__(coordinator, "direction")

    @property
    def native_value(self) -> float | None:
        near = self.coordinator.data.summary.direction_from
        return near.obs.direction if near else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return station_attrs(self.coordinator.data.summary.direction_from)


class LevelSensor(RafalesEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = LEVELS
    _attr_icon = "mdi:alert-octagon-outline"

    def __init__(self, coordinator: RafalesCoordinator) -> None:
        super().__init__(coordinator, "niveau")

    @property
    def native_value(self) -> str:
        return self.coordinator.data.summary.level

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        s = self.coordinator.data.summary
        return {
            "seuil_rafale_kmh": self.coordinator.gust_threshold,
            "seuil_vent_moyen_kmh": self.coordinator.avg_threshold,
            "sources_requises": s.required_sources,
            "sources_en_depassement": sorted(SOURCE_LABELS[x] for x in s.exceeding_sources),
            "stations_en_depassement": [short_station(n) for n in s.exceeding[:10]],
        }


class StationsSensor(RafalesEntity, SensorEntity):
    _attr_icon = "mdi:access-point-network"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator: RafalesCoordinator) -> None:
        super().__init__(coordinator, "stations")

    @property
    def native_value(self) -> int:
        return len(self.coordinator.data.summary.nearby)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        data = self.coordinator.data
        lat, lon, radius = self.coordinator.location
        attrs: dict[str, Any] = {
            "rayon_km": radius,
            "derniere_mise_a_jour": data.updated.isoformat() if data.updated else None,
        }
        for source, status in data.sources.items():
            label = SOURCE_LABELS[source]
            if status.message:
                attrs[label] = f"{status.status} ({status.message})"
            elif status.status == "ok":
                attrs[label] = f"ok - {status.stations} station(s) dans le rayon"
            else:
                attrs[label] = status.status
        attrs["stations_proches"] = [short_station(n) for n in data.summary.nearby[:20]]
        return attrs


class SourceGustSensor(_WindSensor):
    """Rafale la plus forte mesurée par une seule source, pour comparer les réseaux."""

    _attr_icon = "mdi:weather-windy-variant"

    def __init__(self, coordinator: RafalesCoordinator, source: str) -> None:
        super().__init__(coordinator, f"rafale_{source}")
        self._source = source

    @property
    def available(self) -> bool:
        status = self.coordinator.data.sources.get(self._source) if self.coordinator.data else None
        return super().available and status is not None and status.status == "ok"

    @property
    def native_value(self) -> float | None:
        near = self.coordinator.data.summary.max_gust_for(self._source)
        return near.obs.wind_gust if near else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return station_attrs(self.coordinator.data.summary.max_gust_for(self._source))
