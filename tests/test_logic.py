"""Tests de la logique pure (sans Home Assistant)."""

import importlib.util
import pathlib
import unittest
from datetime import datetime, timedelta, timezone

_PATH = pathlib.Path(__file__).parents[1] / "custom_components" / "rafales_live" / "logic.py"
_spec = importlib.util.spec_from_file_location("rafales_logic", _PATH)
logic = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(logic)

NOW = datetime(2026, 11, 28, 18, 0, tzinfo=timezone.utc)
HOME = (50.29, 2.78)  # Arras


def obs(source, sid, lat, lon, avg, gust, minutes_ago=5):
    return logic.Observation(source, sid, sid, lat, lon, avg, gust, 270, NOW - timedelta(minutes=minutes_ago))


def run(observations, min_sources=2, radius=30):
    return logic.aggregate(
        observations,
        latitude=HOME[0],
        longitude=HOME[1],
        radius_km=radius,
        gust_threshold=80,
        avg_threshold=50,
        min_sources=min_sources,
        max_age=timedelta(minutes=90),
        now=NOW,
    )


class ParseTests(unittest.TestCase):
    def test_openwindmap(self):
        payload = {
            "data": [
                {
                    "id": 41,
                    "meta": {"name": " Sauveterre "},
                    "location": {"latitude": 43.45, "longitude": 0.84},
                    "measurements": {
                        "date": "2026-11-28T18:02:32.000Z",
                        "wind_heading": 67.5,
                        "wind_speed_avg": 12.25,
                        "wind_speed_max": 30,
                    },
                    "status": {"state": "on"},
                },
                {"id": 2, "status": {"state": "off"}, "location": {"latitude": 1, "longitude": 1},
                 "measurements": {"wind_speed_avg": 1}},
                {"id": 3, "location": {"latitude": None}, "measurements": {}},
            ]
        }
        result = logic.parse_openwindmap(payload)
        self.assertEqual(len(result), 1)
        o = result[0]
        self.assertEqual((o.name, o.wind_avg, o.wind_gust, o.direction), ("Sauveterre", 12.2, 30.0, 67.5))
        self.assertEqual(o.time, datetime(2026, 11, 28, 18, 2, 32, tzinfo=timezone.utc))

    def test_meteofrance_json_keeps_latest_and_converts(self):
        names = logic.parse_meteofrance_station_names(
            "﻿Id_station;Id_omm;Nom_usuel;Latitude;Longitude\n62160001;07015;LILLE-LESQUIN;50.57;3.09\n"
        )
        self.assertEqual(names, {"62160001": "Lille-Lesquin"})
        payload = [
            {"geo_id_insee": "62160001", "lat": 50.57, "lon": 3.09, "validity_time": "2026-11-28T17:48:00Z",
             "ff": 10, "fxi10": 20, "dd": 250},
            {"geo_id_insee": "62160001", "lat": 50.57, "lon": 3.09, "validity_time": "2026-11-28T17:54:00Z",
             "ff": 15, "fxi10": None, "fxi": 25, "dd": 260},
            {"geo_id_insee": "X", "lat": 1, "lon": 1, "ff": None, "fxi10": None},
        ]
        result = logic.parse_meteofrance(payload, names)
        self.assertEqual(len(result), 1)
        o = result[0]
        self.assertEqual((o.name, o.wind_avg, o.wind_gust, o.direction), ("Lille-Lesquin", 54.0, 90.0, 260))

    def test_meteofrance_slots(self):
        now = datetime(2026, 11, 28, 19, 16, 22, tzinfo=timezone.utc)
        self.assertEqual(
            logic.meteofrance_slots(now),
            ["2026-11-28T19:06:00Z", "2026-11-28T19:00:00Z", "2026-11-28T18:54:00Z"],
        )
        midnight = datetime(2026, 11, 29, 0, 2, tzinfo=timezone.utc)
        self.assertEqual(logic.meteofrance_slots(midnight, 1), ["2026-11-28T23:54:00Z"])

    def test_meteofrance_geojson(self):
        payload = {"features": [{"geometry": {"coordinates": [3.09, 50.57]},
                                 "properties": {"geo_id_insee": "1", "ff": 1, "fxi10": 2}}]}
        o = logic.parse_meteofrance(payload)[0]
        self.assertEqual((o.latitude, o.longitude, o.wind_gust, o.name), (50.57, 3.09, 7.2, "Station 1"))

    def test_infoclimat(self):
        payload = {
            "status": True,
            "stations": [{"id": "000DD", "name": "Arras", "latitude": "50.3", "longitude": "2.8"}],
            "hourly": {
                "000DD": [
                    {"dh_utc": "2026-11-28 16:00:00", "vent_moyen": "20", "vent_rafales": "40"},
                    {"dh_utc": "2026-11-28 17:00:00", "vent_moyen": "30,5", "vent_rafales": "61",
                     "vent_direction": "240"},
                ],
                "_params": {"a": 1},
            },
        }
        o = logic.parse_infoclimat(payload)[0]
        self.assertEqual((o.name, o.wind_avg, o.wind_gust, o.direction), ("Arras", 30.5, 61.0, 240))

    def test_infoclimat_gust_10min_fallback(self):
        # Forme réelle observée le 28/11/2026 : vent_rafales vide, vent_rafales_10min rempli.
        payload = {
            "status": "OK",
            "stations": [{"id": "STATIC9999", "name": "Station test", "latitude": 48.40, "longitude": -4.40}],
            "hourly": {
                "STATIC9999": [{"id_station": "STATIC9999", "dh_utc": "2026-11-28 19:20:00", "vent_moyen": 0.8,
                                "vent_rafales": None, "vent_rafales_10min": 19.3, "vent_direction": 113}],
                "_params": ["STATIC9999"],
            },
        }
        o = logic.parse_infoclimat(payload)[0]
        self.assertEqual((o.wind_avg, o.wind_gust, o.direction), (0.8, 19.3, 113))

    def test_ffvl_paris_time(self):
        beacons = [{"idBalise": "12", "nom": "Mont", "latitude": "45.1", "longitude": "6.1"}]
        readings = [{"idbalise": "12", "date": "2026-11-28 19:00:00", "vitesseVentMoy": "25",
                     "vitesseVentMax": "48", "directVentMoy": "180"},
                    {"idbalise": "99", "vitesseVentMoy": "1"}]
        result = logic.parse_ffvl(beacons, readings)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].time, datetime(2026, 11, 28, 18, 0, tzinfo=timezone.utc))
        self.assertEqual(result[0].wind_gust, 48.0)


class AggregateTests(unittest.TestCase):
    def test_calm(self):
        s = run([obs("openwindmap", "a", 50.3, 2.8, 20, 40)])
        self.assertEqual(s.level, "calme")
        self.assertFalse(s.alert)
        self.assertEqual(s.max_gust.obs.wind_gust, 40)

    def test_single_source_exceeding_is_watch_when_two_required(self):
        s = run([
            obs("openwindmap", "a", 50.3, 2.8, 20, 95),
            obs("meteofrance", "b", 50.35, 2.75, 20, 60),
        ])
        self.assertEqual(s.level, "vigilance")
        self.assertFalse(s.alert)
        self.assertEqual(s.exceeding_sources, {"openwindmap"})

    def test_two_sources_confirm_alert(self):
        s = run([
            obs("openwindmap", "a", 50.3, 2.8, 20, 95),
            obs("meteofrance", "b", 50.35, 2.75, 55, 70),  # vent moyen au-dessus du seuil
        ])
        self.assertTrue(s.alert)
        self.assertEqual(s.level, "alerte")
        self.assertEqual(s.exceeding[0].obs.station_id, "a")

    def test_required_clamped_to_available_sources(self):
        s = run([obs("openwindmap", "a", 50.3, 2.8, 20, 95)], min_sources=3)
        self.assertEqual(s.required_sources, 1)
        self.assertTrue(s.alert)

    def test_far_and_stale_ignored(self):
        s = run([
            obs("openwindmap", "far", 48.85, 2.35, 90, 150),  # Paris, ~160 km
            obs("meteofrance", "old", 50.3, 2.8, 90, 150, minutes_ago=200),
            obs("ffvl", "ok", 50.3, 2.8, 10, 20),
        ])
        self.assertEqual([n.obs.station_id for n in s.nearby], ["ok"])
        self.assertEqual(s.level, "calme")

    def test_direction_fallback(self):
        def o(sid, lat, avg, gust, direction):
            return logic.Observation("infoclimat", sid, sid, lat, 2.78, avg, gust, direction, NOW)
        # La plus forte rafale (a) n'a pas de direction : on prend le plus fort vent moyen (b).
        s = run([o("a", 50.30, 5, 40, None), o("b", 50.31, 20, 30, 250), o("c", 50.29, 1, 2, 90)])
        self.assertEqual(s.direction_from.obs.station_id, "b")
        # Aucune des deux n'en a : la station la plus proche qui la mesure (c).
        s = run([o("a", 50.30, 5, 40, None), o("b", 50.31, 20, 30, None), o("c", 50.29, 1, 2, 90)])
        self.assertEqual(s.direction_from.obs.station_id, "c")
        s = run([o("a", 50.30, 5, 40, None)])
        self.assertIsNone(s.direction_from)

    def test_excluded_stations(self):
        eiffel = logic.Observation("meteofrance", "75107005", "Tour Eiffel", 50.3, 2.8, 60, None, 200, NOW)
        other = obs("meteofrance", "b", 50.31, 2.8, 20, None)
        args = dict(latitude=HOME[0], longitude=HOME[1], radius_km=30, gust_threshold=80, avg_threshold=50,
                    min_sources=1, max_age=timedelta(minutes=90), now=NOW)
        self.assertEqual(logic.aggregate([eiffel, other], **args).level, "alerte")
        for excluded in (["  TOUR eiffel "], ["meteofrance_75107005"], ["", "eiffel"]):
            s = logic.aggregate([eiffel, other], excluded=excluded, **args)
            self.assertEqual([n.obs.station_id for n in s.nearby], ["b"], excluded)
            self.assertEqual(s.level, "calme")
        # Un identifiant d'une autre source ne doit pas exclure par erreur.
        s = logic.aggregate([eiffel, other], excluded=["infoclimat_75107005"], **args)
        self.assertEqual(len(s.nearby), 2)

    def test_max_gust_for_source(self):
        s = run([
            obs("openwindmap", "a", 50.3, 2.8, 20, 30),
            obs("openwindmap", "b", 50.31, 2.8, 20, 45),
            obs("meteofrance", "c", 50.3, 2.8, 20, 60),
        ])
        self.assertEqual(s.max_gust_for("openwindmap").obs.station_id, "b")
        self.assertIsNone(s.max_gust_for("ffvl"))


if __name__ == "__main__":
    unittest.main()
