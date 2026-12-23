"""Constantes de Rafales Vents Live."""

from __future__ import annotations

import logging
from datetime import timedelta

DOMAIN = "rafales_live"
VERSION = "1.1.2"
# Carte Lovelace fournie avec l'intégration, chargée automatiquement
CARD_URL = f"/{DOMAIN}/rafales-live-card.js"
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
CONF_USE_FFVL = "use_ffvl"
CONF_EXCLUDED = "excluded_stations"

DEFAULT_RADIUS_M = 30_000
DEFAULT_GUST_THRESHOLD = 80
DEFAULT_AVG_THRESHOLD = 50
DEFAULT_MIN_SOURCES = 2
DEFAULT_MAX_AGE = 90  # minutes
DEFAULT_SCAN_INTERVAL = 5  # minutes

URL_OPENWINDMAP = "https://api.openwindmap.org/v1/live-with-meta/all"
# API « Package Observations » v1 du portail Météo-France (DPPaquetObs) :
# un seul abonnement donne la liste des stations et le paquet national 6 min.
URL_MF_BASE = "https://public-api.meteofrance.fr/public/DPPaquetObs/v1"
URL_MF_STATIONS = f"{URL_MF_BASE}/liste-stations"
URL_MF_OBS = f"{URL_MF_BASE}/paquet/stations/infrahoraire-6m"
URL_INFOCLIMAT = "https://www.infoclimat.fr/opendata/"
# Open data FFVL sur data.gouv.fr, sans clé. Ces liens permanents redirigent vers
# la dernière version publiée (balises : 1 fois/jour, relevés : toutes les 5 min).
URL_FFVL_BEACONS = "https://www.data.gouv.fr/fr/datasets/r/8d795154-9145-4ab2-99de-6768a36f31ea"
URL_FFVL_READINGS = "https://www.data.gouv.fr/fr/datasets/r/047b2ab9-627f-4e5f-9d68-5b948433c61d"

# Les listes de stations changent rarement : on les relit une fois par jour.
META_REFRESH = timedelta(hours=24)
REQUEST_TIMEOUT = 30
