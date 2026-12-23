"""Récupère les mesures des 4 sources et calcule l'alerte."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any

import aiohttp

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    CONF_AVG_THRESHOLD,
    CONF_EXCLUDED,
    CONF_GUST_THRESHOLD,
    CONF_INFOCLIMAT_STATIONS,
    CONF_INFOCLIMAT_TOKEN,
    CONF_LOCATION,
    CONF_MAX_AGE,
    CONF_METEOFRANCE_KEY,
    CONF_MIN_SOURCES,
    CONF_SCAN_INTERVAL,
    CONF_USE_FFVL,
    CONF_USE_OPENWINDMAP,
    DEFAULT_AVG_THRESHOLD,
    DEFAULT_GUST_THRESHOLD,
    DEFAULT_MAX_AGE,
    DEFAULT_MIN_SOURCES,
    DEFAULT_RADIUS_M,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    LOGGER,
    META_REFRESH,
    REQUEST_TIMEOUT,
    URL_FFVL_BEACONS,
    URL_FFVL_READINGS,
    URL_INFOCLIMAT,
    URL_MF_OBS,
    URL_MF_STATIONS,
    URL_OPENWINDMAP,
)
from .logic import (
    SOURCE_FFVL,
    SOURCE_INFOCLIMAT,
    SOURCE_METEOFRANCE,
    SOURCE_OPENWINDMAP,
    Observation,
    Summary,
    aggregate,
    meteofrance_slots,
    parse_ffvl,
    parse_infoclimat,
    parse_meteofrance,
    parse_meteofrance_station_names,
    parse_openwindmap,
    recent_observations,
)

STATUS_OK = "ok"
STATUS_ERROR = "erreur"
STATUS_DISABLED = "desactivee"


class SourceError(Exception):
    """Erreur lisible renvoyée par une source."""


@dataclass
class SourceStatus:
    status: str
    message: str | None = None
    stations: int = 0


@dataclass
class RafalesData:
    summary: Summary
    sources: dict[str, SourceStatus] = field(default_factory=dict)
    updated: datetime | None = None


def entry_settings(entry: ConfigEntry) -> dict[str, Any]:
    """Réglages effectifs : les options écrasent les données de départ."""
    return {**entry.data, **entry.options}


def parse_station_list(text: str | None) -> list[str]:
    if not text:
        return []
    return [s.strip() for s in text.replace(";", ",").replace(" ", ",").split(",") if s.strip()]


class RafalesCoordinator(DataUpdateCoordinator[RafalesData]):
    """Interroge les sources en parallèle toutes les quelques minutes."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        settings = entry_settings(entry)
        super().__init__(
            hass,
            LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(
                minutes=int(settings.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL))
            ),
        )
        self.settings = settings
        self.session = async_get_clientsession(hass)
        self._mf_names: dict[str, str] = {}
        self._mf_names_at: datetime | None = None
        self._mf_last: list[Observation] = []
        self._ffvl_beacons: Any = None
        self._ffvl_beacons_at: datetime | None = None

    # ------------------------------------------------------------------ réglages

    @property
    def location(self) -> tuple[float, float, float]:
        loc = self.settings.get(CONF_LOCATION) or {}
        lat = loc.get("latitude", self.hass.config.latitude)
        lon = loc.get("longitude", self.hass.config.longitude)
        radius_km = float(loc.get("radius", DEFAULT_RADIUS_M)) / 1000
        return float(lat), float(lon), radius_km

    @property
    def gust_threshold(self) -> float:
        return float(self.settings.get(CONF_GUST_THRESHOLD, DEFAULT_GUST_THRESHOLD))

    @property
    def max_age(self) -> timedelta:
        return timedelta(minutes=int(self.settings.get(CONF_MAX_AGE, DEFAULT_MAX_AGE)))

    @property
    def avg_threshold(self) -> float:
        return float(self.settings.get(CONF_AVG_THRESHOLD, DEFAULT_AVG_THRESHOLD))

    def enabled_sources(self) -> dict[str, bool]:
        s = self.settings
        return {
            SOURCE_OPENWINDMAP: bool(s.get(CONF_USE_OPENWINDMAP, True)),
            SOURCE_METEOFRANCE: bool(s.get(CONF_METEOFRANCE_KEY)),
            SOURCE_INFOCLIMAT: bool(s.get(CONF_INFOCLIMAT_TOKEN))
            and bool(parse_station_list(s.get(CONF_INFOCLIMAT_STATIONS))),
            SOURCE_FFVL: bool(s.get(CONF_USE_FFVL, True)),
        }

    # ------------------------------------------------------------------ HTTP

    async def _get(
        self,
        url: str,
        *,
        params: Any = None,
        headers: dict[str, str] | None = None,
        as_text: bool = False,
    ) -> Any:
        try:
            async with self.session.get(
                url,
                params=params,
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=REQUEST_TIMEOUT),
            ) as resp:
                if resp.status in (401, 403):
                    raise SourceError(f"clé refusée (HTTP {resp.status})")
                if resp.status == 429:
                    raise SourceError("trop de requêtes (HTTP 429)")
                if resp.status >= 400:
                    # On garde le début de la réponse : les API y expliquent souvent l'erreur.
                    body = " ".join((await resp.text()).split())[:200]
                    raise SourceError(f"HTTP {resp.status}" + (f" : {body}" if body else ""))
                if resp.status == 204:
                    return None  # pas (encore) de données pour cette requête
                if as_text:
                    return await resp.text()
                return await resp.json(content_type=None)
        except asyncio.TimeoutError as err:
            raise SourceError("délai dépassé") from err
        except aiohttp.ClientError as err:
            raise SourceError(f"connexion impossible ({err})") from err
        except ValueError as err:
            raise SourceError("réponse illisible") from err

    def _stale(self, when: datetime | None) -> bool:
        return when is None or datetime.now(timezone.utc) - when > META_REFRESH

    # ------------------------------------------------------------------ sources

    async def _fetch_openwindmap(self) -> list[Observation]:
        return parse_openwindmap(await self._get(URL_OPENWINDMAP))

    async def _fetch_meteofrance(self) -> list[Observation]:
        headers = {"apikey": self.settings[CONF_METEOFRANCE_KEY], "accept": "*/*"}
        if self._stale(self._mf_names_at):
            try:
                text = await self._get(URL_MF_STATIONS, headers=headers, as_text=True)
                self._mf_names = parse_meteofrance_station_names(text)
                self._mf_names_at = datetime.now(timezone.utc)
            except SourceError as err:
                LOGGER.debug("Liste des stations Météo-France indisponible : %s", err)
        # Le paquet national est publié par pas de 6 min, avec un peu de retard :
        # on demande les derniers pas un par un (la date est obligatoire).
        errors: list[str] = []
        for date in meteofrance_slots(datetime.now(timezone.utc)):
            params = {"format": "json", "date": date}
            try:
                payload = await self._get(URL_MF_OBS, params=params, headers=headers)
            except SourceError as err:
                if "clé refusée" in str(err):
                    self._mf_last = []
                    raise
                errors.append(f"{date} → {err}")
                continue
            observations = parse_meteofrance(payload, self._mf_names)
            if observations:
                self._mf_last = observations
                return observations
            errors.append(f"{date} → aucune donnée")
        raise SourceError(" | ".join(errors))

    async def _fetch_infoclimat(self) -> list[Observation]:
        today = datetime.now(timezone.utc).date()
        params: list[tuple[str, str]] = [
            ("version", "2"),
            ("method", "get"),
            ("format", "json"),
            ("start", (today - timedelta(days=1)).isoformat()),
            ("end", today.isoformat()),
            ("token", self.settings[CONF_INFOCLIMAT_TOKEN]),
        ]
        params += [
            ("stations[]", sid)
            for sid in parse_station_list(self.settings.get(CONF_INFOCLIMAT_STATIONS))
        ]
        payload = await self._get(URL_INFOCLIMAT, params=params)
        if isinstance(payload, dict) and payload.get("status") is False:
            raise SourceError(str(payload.get("error") or "requête refusée"))
        return parse_infoclimat(payload)

    async def _fetch_ffvl(self) -> list[Observation]:
        if self._ffvl_beacons is None or self._stale(self._ffvl_beacons_at):
            self._ffvl_beacons = await self._get(URL_FFVL_BEACONS)
            self._ffvl_beacons_at = datetime.now(timezone.utc)
        readings = await self._get(URL_FFVL_READINGS)
        return parse_ffvl(self._ffvl_beacons, readings)

    # ------------------------------------------------------------------ cycle

    async def _async_update_data(self) -> RafalesData:
        fetchers = {
            SOURCE_OPENWINDMAP: self._fetch_openwindmap,
            SOURCE_METEOFRANCE: self._fetch_meteofrance,
            SOURCE_INFOCLIMAT: self._fetch_infoclimat,
            SOURCE_FFVL: self._fetch_ffvl,
        }
        enabled = [name for name, on in self.enabled_sources().items() if on]
        results = await asyncio.gather(
            *(fetchers[name]() for name in enabled), return_exceptions=True
        )

        statuses: dict[str, SourceStatus] = {
            name: SourceStatus(STATUS_DISABLED) for name in fetchers
        }
        observations: list[Observation] = []
        kept: list[Observation] = []
        for name, result in zip(enabled, results):
            if isinstance(result, BaseException):
                message = str(result) if isinstance(result, SourceError) else repr(result)
                LOGGER.warning("Source %s en échec : %s", name, message)
                statuses[name] = SourceStatus(STATUS_ERROR, message)
                if name == SOURCE_METEOFRANCE:
                    # coupure courte : les dernières mesures servent tant qu'elles sont assez récentes
                    kept = recent_observations(self._mf_last, self.max_age)
                    observations.extend(kept)
                continue
            observations.extend(result)
            statuses[name] = SourceStatus(STATUS_OK)

        if enabled and not kept and all(statuses[n].status == STATUS_ERROR for n in enabled):
            raise UpdateFailed(
                "Aucune source n'a répondu : "
                + ", ".join(f"{n} ({statuses[n].message})" for n in enabled)
            )

        lat, lon, radius_km = self.location
        summary = aggregate(
            observations,
            latitude=lat,
            longitude=lon,
            radius_km=radius_km,
            gust_threshold=self.gust_threshold,
            avg_threshold=self.avg_threshold,
            min_sources=int(self.settings.get(CONF_MIN_SOURCES, DEFAULT_MIN_SOURCES)),
            max_age=self.max_age,
            excluded=self.settings.get(CONF_EXCLUDED) or [],
        )
        for near in summary.nearby:
            statuses[near.obs.source].stations += 1

        return RafalesData(summary=summary, sources=statuses, updated=datetime.now(timezone.utc))
