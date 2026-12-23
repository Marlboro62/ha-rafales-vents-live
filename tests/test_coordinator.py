"""Tests du coordinateur pendant une coupure de Météo-France (Home Assistant simulé)."""

import importlib
import pathlib
import sys
import types
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

try:
    import aiohttp  # noqa: F401
except ImportError as err:
    raise unittest.SkipTest("aiohttp absent") from err

_PKG = pathlib.Path(__file__).parents[1] / "custom_components" / "rafales_live"


class _Coordinator:
    def __class_getitem__(cls, item):
        return cls

    def __init__(self, hass, logger, **kwargs):
        self.hass = hass


class _UpdateFailed(Exception):
    pass


def _load():
    """Charge coordinator.py sans exécuter le __init__ de l'intégration."""
    fakes = {
        "homeassistant": {},
        "homeassistant.config_entries": {"ConfigEntry": object},
        "homeassistant.core": {"HomeAssistant": object},
        "homeassistant.helpers": {},
        "homeassistant.helpers.aiohttp_client": {"async_get_clientsession": lambda hass: None},
        "homeassistant.helpers.update_coordinator": {
            "DataUpdateCoordinator": _Coordinator,
            "UpdateFailed": _UpdateFailed,
        },
    }
    modules = {}
    for name, attrs in fakes.items():
        modules[name] = types.ModuleType(name)
        vars(modules[name]).update(attrs)
    pkg = types.ModuleType("rafales_test")
    pkg.__path__ = [str(_PKG)]
    modules["rafales_test"] = pkg
    with mock.patch.dict(sys.modules, modules):
        return importlib.import_module("rafales_test.coordinator")


C = _load()


def payload(minutes_ago):
    when = datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)
    return [{"geo_id_insee": "62001", "lat": 50.29, "lon": 2.78, "ff": 20,
             "validity_time": when.strftime("%Y-%m-%dT%H:%M:%SZ")}]


class OutageTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        hass = types.SimpleNamespace(config=types.SimpleNamespace(latitude=50.29, longitude=2.78))
        data = {C.CONF_METEOFRANCE_KEY: "cle-de-test", C.CONF_USE_OPENWINDMAP: False, C.CONF_USE_FFVL: False}
        self.coord = C.RafalesCoordinator(hass, types.SimpleNamespace(data=data, options={}))
        self.answer = None
        self.dates = []
        self.coord._get = self._get
        C.LOGGER.disabled = True
        self.addCleanup(setattr, C.LOGGER, "disabled", False)

    async def _get(self, url, *, params=None, headers=None, as_text=False):
        if url == C.URL_MF_STATIONS:
            raise C.SourceError("liste indisponible")
        self.dates.append(params.get("date"))
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer

    async def test_coupure_courte_garde_les_mesures(self):
        self.answer = payload(10)
        self.assertEqual(len((await self.coord._async_update_data()).summary.nearby), 1)
        self.answer = C.SourceError("connexion impossible")
        data = await self.coord._async_update_data()
        self.assertEqual(len(data.summary.nearby), 1)
        status = data.sources[C.SOURCE_METEOFRANCE]
        self.assertEqual((status.status, status.stations), (C.STATUS_ERROR, 1))

    async def test_mesures_trop_vieilles_abandonnees(self):
        self.answer = payload(91)
        await self.coord._async_update_data()
        self.answer = C.SourceError("connexion impossible")
        with self.assertRaises(_UpdateFailed):
            await self.coord._async_update_data()

    async def test_cle_refusee_ne_garde_rien(self):
        self.answer = payload(10)
        await self.coord._async_update_data()
        self.answer = C.SourceError("clé refusée (HTTP 401)")
        with self.assertRaises(_UpdateFailed):
            await self.coord._async_update_data()

    async def test_toujours_une_date_et_toutes_les_erreurs(self):
        self.answer = C.SourceError("connexion impossible")
        with self.assertRaises(C.SourceError) as ctx:
            await self.coord._fetch_meteofrance()
        self.assertEqual(len(self.dates), 3)
        self.assertNotIn(None, self.dates)
        self.assertEqual(str(ctx.exception).count("connexion impossible"), 3)


if __name__ == "__main__":
    unittest.main()
