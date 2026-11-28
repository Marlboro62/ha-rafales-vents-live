"""Constantes de Rafales Live."""

from __future__ import annotations

import logging
from datetime import timedelta

DOMAIN = "rafales_live"
LOGGER = logging.getLogger(__package__)

CONF_LOCATION = "location"
CONF_GUST_THRESHOLD = "gust_threshold"
CONF_AVG_THRESHOLD = "avg_threshold"
CONF_MIN_SOURCES = "min_sources"
CONF_MAX_AGE = "max_age"
CONF_SCAN_INTERVAL = "scan_interval"
CONF_USE_OPENWINDMAP = "use_openwindmap"
CONF_METEOFRANCE_KEY = "meteofrance_api_key"
CONF_INFOCLIMAT_TOKEN = "infoclimat_token"
CONF_INFOCLIMAT_STATIONS = "infoclimat_stations"
CONF_FFVL_KEY = "ffvl_key"

DEFAULT_RADIUS_M = 30_000
DEFAULT_GUST_THRESHOLD = 80
DEFAULT_AVG_THRESHOLD = 50
DEFAULT_MIN_SOURCES = 2
DEFAULT_MAX_AGE = 90  # minutes
DEFAULT_SCAN_INTERVAL = 5  # minutes

URL_OPENWINDMAP = "https://api.pioupiou.fr/v1/live-with-meta/all"
# API « Package Observations » v1 du portail Météo-France (DPPaquetObs) :
# un seul abonnement donne la liste des stations et le paquet national 6 min.
URL_MF_BASE = "https://public-api.meteofrance.fr/public/DPPaquetObs/v1"
URL_MF_STATIONS = f"{URL_MF_BASE}/liste-stations"
URL_MF_OBS = f"{URL_MF_BASE}/paquet/stations/infrahoraire-6m"
URL_INFOCLIMAT = "https://www.infoclimat.fr/opendata/"
URL_FFVL = "https://data.ffvl.fr/api/"

# Les listes de stations changent rarement : on les relit une fois par jour.
META_REFRESH = timedelta(hours=24)
REQUEST_TIMEOUT = 30
