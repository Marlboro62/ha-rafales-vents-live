"""Logique pure de Rafales Vents Live : lecture des sources et calcul de l'alerte.

Ce module n'importe rien de Home Assistant, pour pouvoir être testé seul.
Toutes les vitesses sont en km/h, toutes les dates en UTC (datetime avec fuseau).
"""

from __future__ import annotations

import csv
import io
import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Iterable
from zoneinfo import ZoneInfo

SOURCE_OPENWINDMAP = "openwindmap"
SOURCE_METEOFRANCE = "meteofrance"
SOURCE_INFOCLIMAT = "infoclimat"
SOURCE_FFVL = "ffvl"

SOURCE_LABELS = {
    SOURCE_OPENWINDMAP: "OpenWindMap",
    SOURCE_METEOFRANCE: "Météo-France",
    SOURCE_INFOCLIMAT: "Infoclimat",
    SOURCE_FFVL: "FFVL",
}

LEVEL_CALM = "calme"
LEVEL_WATCH = "vigilance"
LEVEL_ALERT = "alerte"
LEVELS = [LEVEL_CALM, LEVEL_WATCH, LEVEL_ALERT]

MS_TO_KMH = 3.6
PARIS = ZoneInfo("Europe/Paris")


@dataclass(frozen=True)
class Observation:
    """Une mesure de vent à une station."""

    source: str
    station_id: str
    name: str
    latitude: float
    longitude: float
    wind_avg: float | None
    wind_gust: float | None
    direction: float | None
    time: datetime | None

    @property
    def uid(self) -> str:
        return f"{self.source}_{self.station_id}"


@dataclass(frozen=True)
class NearbyObservation:
    obs: Observation
    distance_km: float


@dataclass
class Summary:
    """Résultat de l'agrégation autour du point surveillé."""

    nearby: list[NearbyObservation] = field(default_factory=list)
    max_gust: NearbyObservation | None = None
    max_avg: NearbyObservation | None = None
    sources_with_data: set[str] = field(default_factory=set)
    exceeding: list[NearbyObservation] = field(default_factory=list)
    exceeding_sources: set[str] = field(default_factory=set)
    required_sources: int = 1
    alert: bool = False
    level: str = LEVEL_CALM

    @property
    def direction_from(self) -> NearbyObservation | None:
        """Station dont on donne la direction du vent.

        Celle de la plus forte rafale si elle mesure la direction, sinon celle du plus
        fort vent moyen, sinon la station la plus proche qui la mesure.
        """
        for near in (self.max_gust, self.max_avg):
            if near is not None and near.obs.direction is not None:
                return near
        return next((n for n in self.nearby if n.obs.direction is not None), None)

    def max_gust_for(self, source: str) -> NearbyObservation | None:
        candidates = [n for n in self.nearby if n.obs.source == source and n.obs.wind_gust is not None]
        return max(candidates, key=lambda n: n.obs.wind_gust, default=None)


# --------------------------------------------------------------------------- utilitaires


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _num(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        result = float(str(value).replace(",", "."))
    except (TypeError, ValueError):
        return None
    if math.isnan(result):
        return None
    return result


def _first_num(data: dict[str, Any], *keys: str) -> float | None:
    for key in keys:
        value = _num(data.get(key))
        if value is not None:
            return value
    return None


def _parse_time(value: Any, naive_tz: timezone | ZoneInfo = timezone.utc) -> datetime | None:
    """Lit une date ISO ou « AAAA-MM-JJ HH:MM:SS ». Une date sans fuseau prend `naive_tz`."""
    if not value:
        return None
    text = str(value).strip().replace("Z", "+00:00")
    try:
        result = datetime.fromisoformat(text)
    except ValueError:
        return None
    if result.tzinfo is None:
        result = result.replace(tzinfo=naive_tz)
    return result.astimezone(timezone.utc)


def _round(value: float | None) -> float | None:
    return None if value is None else round(value, 1)


# --------------------------------------------------------------------------- OpenWindMap


def parse_openwindmap(payload: dict[str, Any]) -> list[Observation]:
    """api.openwindmap.org/v1/live-with-meta/all : vitesses déjà en km/h."""
    result: list[Observation] = []
    for item in payload.get("data") or []:
        status = item.get("status") or {}
        if status.get("state") not in (None, "on"):
            continue
        loc = item.get("location") or {}
        meas = item.get("measurements") or {}
        lat, lon = _num(loc.get("latitude")), _num(loc.get("longitude"))
        if lat is None or lon is None:
            continue
        avg = _num(meas.get("wind_speed_avg"))
        gust = _num(meas.get("wind_speed_max"))
        if avg is None and gust is None:
            continue
        meta = item.get("meta") or {}
        result.append(
            Observation(
                source=SOURCE_OPENWINDMAP,
                station_id=str(item.get("id")),
                name=(meta.get("name") or f"Pioupiou {item.get('id')}").strip(),
                latitude=lat,
                longitude=lon,
                wind_avg=_round(avg),
                wind_gust=_round(gust),
                direction=_num(meas.get("wind_heading")),
                time=_parse_time(meas.get("date")),
            )
        )
    return result


# --------------------------------------------------------------------------- Météo-France


def parse_meteofrance_station_names(csv_text: str) -> dict[str, str]:
    """DPPaquetObs /v1/liste-stations : CSV séparé par « ; » (Id_station;...;Nom_usuel;...)."""
    names: dict[str, str] = {}
    reader = csv.DictReader(io.StringIO(csv_text.lstrip("﻿")), delimiter=";")
    for row in reader:
        sid = (row.get("Id_station") or "").strip()
        name = (row.get("Nom_usuel") or "").strip()
        if sid and name:
            names[sid] = name.title()
    return names


def meteofrance_slots(now: datetime, count: int = 3) -> list[str]:
    """Derniers pas de 6 min publiés, du plus récent au plus ancien (format attendu par l'API).

    Le pas en cours n'est jamais publié tout de suite : on commence au pas précédent.
    """
    now = now.astimezone(timezone.utc).replace(second=0, microsecond=0)
    current = now.replace(minute=now.minute - now.minute % 6)
    return [
        (current - timedelta(minutes=6 * (i + 1))).strftime("%Y-%m-%dT%H:%M:00Z")
        for i in range(count)
    ]


def _meteofrance_rows(payload: Any) -> list[dict[str, Any]]:
    """Lignes d'un paquet Météo-France, en JSON (liste) ou en GeoJSON."""
    if isinstance(payload, dict) and "features" in payload:
        rows = []
        for feat in payload["features"]:
            props = dict(feat.get("properties") or {})
            coords = (feat.get("geometry") or {}).get("coordinates") or []
            if len(coords) >= 2:
                props.setdefault("lon", coords[0])
                props.setdefault("lat", coords[1])
            rows.append(props)
        return rows
    if isinstance(payload, list):
        return [r for r in payload if isinstance(r, dict)]
    return []


def parse_meteofrance(payload: Any, names: dict[str, str] | None = None) -> list[Observation]:
    """DPPaquetObs /v1/paquet/stations/infrahoraire-6m?format=json (ou geojson).

    ff = vent moyen 10 min (m/s). Les champs de rafale (fxi10 ici, fxi dans le paquet
    horaire) sont vides pour toutes les stations dans l'open data (constaté le
    28/11/2026 sur 1 880 et 2 053 stations) : Météo-France ne fournit que le vent moyen.
    On lit quand même fxi10/fxi au cas où ils seraient remplis un jour.
    """
    names = names or {}
    rows = _meteofrance_rows(payload)

    # Le paquet peut contenir plusieurs pas de temps : on garde le plus récent par station.
    latest: dict[str, Observation] = {}
    for row in rows:
        sid = str(row.get("geo_id_insee") or row.get("id_station") or "").strip()
        lat, lon = _num(row.get("lat")), _num(row.get("lon"))
        if not sid or lat is None or lon is None:
            continue
        avg = _num(row.get("ff"))
        gust = _first_num(row, "fxi10", "fxi")  # fxy est un vent moyen, pas une rafale
        if avg is None and gust is None:
            continue
        obs = Observation(
            source=SOURCE_METEOFRANCE,
            station_id=sid,
            name=names.get(sid, f"Station {sid}"),
            latitude=lat,
            longitude=lon,
            wind_avg=_round(avg * MS_TO_KMH) if avg is not None else None,
            wind_gust=_round(gust * MS_TO_KMH) if gust is not None else None,
            direction=_first_num(row, "dd", "dxi10"),
            time=_parse_time(row.get("validity_time") or row.get("reference_time")),
        )
        previous = latest.get(sid)
        if previous is None or (obs.time and (previous.time is None or obs.time > previous.time)):
            latest[sid] = obs
    return list(latest.values())


# --------------------------------------------------------------------------- Infoclimat


def parse_infoclimat(payload: dict[str, Any]) -> list[Observation]:
    """infoclimat.fr/opendata (format json) : vent_moyen / vent_rafales(_10min) en km/h, dh_utc en UTC.

    Malgré son nom, « hourly » contient des relevés toutes les 10 min.
    """
    meta: dict[str, dict[str, Any]] = {}
    for st in payload.get("stations") or []:
        meta[str(st.get("id"))] = st

    result: list[Observation] = []
    hourly = payload.get("hourly") or {}
    for sid, records in hourly.items():
        if not isinstance(records, list):
            continue  # la clé « _params » n'est pas une station
        st = meta.get(str(sid), {})
        lat, lon = _num(st.get("latitude")), _num(st.get("longitude"))
        if lat is None or lon is None:
            continue
        best: Observation | None = None
        for rec in records:
            avg = _num(rec.get("vent_moyen"))
            # Les stations récentes ne remplissent que la rafale max sur 10 min.
            gust = _first_num(rec, "vent_rafales", "vent_rafales_10min")
            if avg is None and gust is None:
                continue
            when = _parse_time(rec.get("dh_utc"))
            if best is not None and when is not None and best.time is not None and when <= best.time:
                continue
            best = Observation(
                source=SOURCE_INFOCLIMAT,
                station_id=str(sid),
                name=str(st.get("name") or sid),
                latitude=lat,
                longitude=lon,
                wind_avg=_round(avg),
                wind_gust=_round(gust),
                direction=_num(rec.get("vent_direction")),
                time=when,
            )
        if best is not None:
            result.append(best)
    return result


# --------------------------------------------------------------------------- FFVL


def parse_ffvl(beacons: Any, readings: Any) -> list[Observation]:
    """balises.json + releves.json de l'open data FFVL (km/h).

    Les dates ont un fuseau (« 2026-11-28T20:29:44+01:00 ») ; sans fuseau, heure de Paris.
    """

    def _rows(data: Any) -> list[dict[str, Any]]:
        if isinstance(data, list):
            return [r for r in data if isinstance(r, dict)]
        if isinstance(data, dict):
            return [r for r in data.values() if isinstance(r, dict)]
        return []

    def _id(row: dict[str, Any]) -> str:
        return str(row.get("idBalise") or row.get("idbalise") or row.get("id") or "").strip()

    meta = {_id(b): b for b in _rows(beacons) if _id(b)}
    latest: dict[str, Observation] = {}
    for rec in _rows(readings):
        sid = _id(rec)
        info = meta.get(sid)
        if not sid or info is None or str(info.get("en_maintenance") or 0) not in ("0", ""):
            continue
        lat, lon = _num(info.get("latitude")), _num(info.get("longitude"))
        if lat is None or lon is None:
            continue
        avg = _num(rec.get("vitesseVentMoy"))
        gust = _num(rec.get("vitesseVentMax"))
        if avg is None and gust is None:
            continue
        obs = Observation(
            source=SOURCE_FFVL,
            station_id=sid,
            name=str(info.get("nom") or f"Balise {sid}").strip(),
            latitude=lat,
            longitude=lon,
            wind_avg=_round(avg),
            wind_gust=_round(gust),
            direction=_num(rec.get("directVentMoy")),
            time=_parse_time(rec.get("date"), naive_tz=PARIS),
        )
        previous = latest.get(sid)
        if previous is None or (obs.time and (previous.time is None or obs.time > previous.time)):
            latest[sid] = obs
    return list(latest.values())


# --------------------------------------------------------------------------- agrégation


def is_excluded(obs: Observation, excluded: Iterable[str]) -> bool:
    """Vrai si la station est dans la liste à ignorer.

    Chaque entrée est soit l'identifiant complet (« meteofrance_75107005 »), soit un
    morceau du nom (« tour eiffel »), sans tenir compte des majuscules.
    """
    uid, name = obs.uid.casefold(), obs.name.casefold()
    return any(e == uid or e in name for e in excluded)


def recent_observations(
    observations: Iterable[Observation], max_age: timedelta, now: datetime | None = None
) -> list[Observation]:
    """Mesures datées et encore assez récentes, réutilisables pendant une coupure de la source."""
    now = now or datetime.now(timezone.utc)
    return [o for o in observations if o.time is not None and now - o.time <= max_age]


def aggregate(
    observations: Iterable[Observation],
    *,
    latitude: float,
    longitude: float,
    radius_km: float,
    gust_threshold: float,
    avg_threshold: float,
    min_sources: int,
    max_age: timedelta,
    now: datetime | None = None,
    excluded: Iterable[str] = (),
) -> Summary:
    """Garde les stations proches et récentes, puis décide du niveau d'alerte.

    - « vigilance » : au moins une station dépasse un seuil.
    - « alerte » : des stations d'au moins `min_sources` sources différentes dépassent
      un seuil (ramené au nombre de sources qui ont répondu, pour ne jamais être bloqué).
    """
    now = now or datetime.now(timezone.utc)
    summary = Summary()
    excluded = [e for e in (x.strip().casefold() for x in excluded) if e]

    for obs in observations:
        if excluded and is_excluded(obs, excluded):
            continue
        if obs.time is not None and now - obs.time > max_age:
            continue
        dist = haversine_km(latitude, longitude, obs.latitude, obs.longitude)
        if dist > radius_km:
            continue
        summary.nearby.append(NearbyObservation(obs, round(dist, 1)))

    summary.nearby.sort(key=lambda n: n.distance_km)
    summary.sources_with_data = {n.obs.source for n in summary.nearby}

    gusts = [n for n in summary.nearby if n.obs.wind_gust is not None]
    avgs = [n for n in summary.nearby if n.obs.wind_avg is not None]
    summary.max_gust = max(gusts, key=lambda n: n.obs.wind_gust, default=None)
    summary.max_avg = max(avgs, key=lambda n: n.obs.wind_avg, default=None)

    summary.exceeding = sorted(
        (
            n
            for n in summary.nearby
            if (n.obs.wind_gust is not None and n.obs.wind_gust >= gust_threshold)
            or (n.obs.wind_avg is not None and n.obs.wind_avg >= avg_threshold)
        ),
        key=lambda n: -(n.obs.wind_gust or n.obs.wind_avg or 0),
    )
    summary.exceeding_sources = {n.obs.source for n in summary.exceeding}
    summary.required_sources = max(1, min(min_sources, len(summary.sources_with_data)))

    if summary.exceeding and len(summary.exceeding_sources) >= summary.required_sources:
        summary.alert = True
        summary.level = LEVEL_ALERT
    elif summary.exceeding:
        summary.level = LEVEL_WATCH
    return summary
