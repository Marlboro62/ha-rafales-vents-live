"""Configuration depuis l'interface : lieu, rayon, seuils et clés des sources."""

from __future__ import annotations

from typing import Any

import aiohttp
import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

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
    REQUEST_TIMEOUT,
    URL_MF_STATIONS,
)
from .coordinator import parse_station_list
from .logic import SOURCE_LABELS

SPEED = selector.NumberSelector(
    selector.NumberSelectorConfig(
        min=10, max=250, step=1, unit_of_measurement="km/h", mode=selector.NumberSelectorMode.BOX
    )
)
SECRET = selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD))


def _schema(
    hass: HomeAssistant,
    current: dict[str, Any],
    with_name: bool,
    station_choices: list[selector.SelectOptionDict] | None = None,
) -> vol.Schema:
    location = current.get(CONF_LOCATION) or {
        "latitude": hass.config.latitude,
        "longitude": hass.config.longitude,
        "radius": DEFAULT_RADIUS_M,
    }
    fields: dict[Any, Any] = {}
    if with_name:
        fields[vol.Required(CONF_NAME, default=current.get(CONF_NAME, "Rafales Vents Live"))] = str
    fields.update(
        {
            vol.Required(CONF_LOCATION, default=location): selector.LocationSelector(
                selector.LocationSelectorConfig(radius=True, icon="mdi:weather-windy")
            ),
            vol.Required(
                CONF_GUST_THRESHOLD, default=current.get(CONF_GUST_THRESHOLD, DEFAULT_GUST_THRESHOLD)
            ): SPEED,
            vol.Required(
                CONF_AVG_THRESHOLD, default=current.get(CONF_AVG_THRESHOLD, DEFAULT_AVG_THRESHOLD)
            ): SPEED,
            vol.Required(
                CONF_MIN_SOURCES, default=current.get(CONF_MIN_SOURCES, DEFAULT_MIN_SOURCES)
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(min=1, max=4, step=1, mode=selector.NumberSelectorMode.SLIDER)
            ),
            vol.Required(
                CONF_MAX_AGE, default=current.get(CONF_MAX_AGE, DEFAULT_MAX_AGE)
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=15, max=360, step=5, unit_of_measurement="min", mode=selector.NumberSelectorMode.BOX
                )
            ),
            vol.Required(
                CONF_SCAN_INTERVAL, default=current.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=2, max=60, step=1, unit_of_measurement="min", mode=selector.NumberSelectorMode.BOX
                )
            ),
            vol.Required(
                CONF_USE_OPENWINDMAP, default=current.get(CONF_USE_OPENWINDMAP, True)
            ): selector.BooleanSelector(),
            vol.Optional(
                CONF_METEOFRANCE_KEY,
                description={"suggested_value": current.get(CONF_METEOFRANCE_KEY)},
            ): SECRET,
            vol.Optional(
                CONF_INFOCLIMAT_TOKEN,
                description={"suggested_value": current.get(CONF_INFOCLIMAT_TOKEN)},
            ): SECRET,
            vol.Optional(
                CONF_INFOCLIMAT_STATIONS,
                description={"suggested_value": current.get(CONF_INFOCLIMAT_STATIONS)},
            ): str,
            vol.Required(
                CONF_USE_FFVL, default=current.get(CONF_USE_FFVL, True)
            ): selector.BooleanSelector(),
            vol.Optional(
                CONF_EXCLUDED, default=list(current.get(CONF_EXCLUDED) or [])
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=_with_current(station_choices or [], current.get(CONF_EXCLUDED) or []),
                    multiple=True,
                    custom_value=True,
                    sort=False,
                )
            ),
        }
    )
    return vol.Schema(fields)


def _with_current(
    choices: list[selector.SelectOptionDict], excluded: list[str]
) -> list[selector.SelectOptionDict]:
    """Garde visibles les stations déjà ignorées, qui ne sont plus dans la liste des proches."""
    known = {c["value"] for c in choices}
    return [selector.SelectOptionDict(value=e, label=e) for e in excluded if e not in known] + choices


def _clean(user_input: dict[str, Any]) -> dict[str, Any]:
    data = dict(user_input)
    for key in (CONF_METEOFRANCE_KEY, CONF_INFOCLIMAT_TOKEN, CONF_INFOCLIMAT_STATIONS):
        # On garde "" plutôt que de supprimer la clé : une clé vidée dans les options
        # doit bien écraser l'ancienne valeur de la configuration initiale.
        data[key] = (data.get(key) or "").strip()
    for key in (CONF_MIN_SOURCES, CONF_MAX_AGE, CONF_SCAN_INTERVAL):
        data[key] = int(data[key])
    data[CONF_EXCLUDED] = [e.strip() for e in data.get(CONF_EXCLUDED) or [] if e and e.strip()]
    return data


async def _validate(hass: HomeAssistant, data: dict[str, Any]) -> dict[str, str]:
    errors: dict[str, str] = {}
    has_ic = bool(data.get(CONF_INFOCLIMAT_TOKEN))
    has_ic_stations = bool(parse_station_list(data.get(CONF_INFOCLIMAT_STATIONS)))
    if has_ic != has_ic_stations:
        errors[CONF_INFOCLIMAT_STATIONS] = "infoclimat_incomplete"
    if not (
        data.get(CONF_USE_OPENWINDMAP)
        or data.get(CONF_METEOFRANCE_KEY)
        or (has_ic and has_ic_stations)
        or data.get(CONF_USE_FFVL)
    ):
        errors["base"] = "no_source"

    key = data.get(CONF_METEOFRANCE_KEY)
    if key and not errors:
        session = async_get_clientsession(hass)
        try:
            async with session.get(
                URL_MF_STATIONS,
                headers={"apikey": key, "accept": "*/*"},
                timeout=aiohttp.ClientTimeout(total=REQUEST_TIMEOUT),
            ) as resp:
                if resp.status in (401, 403):
                    errors[CONF_METEOFRANCE_KEY] = "invalid_meteofrance_key"
        except (aiohttp.ClientError, TimeoutError):
            # Panne passagère : on n'empêche pas l'enregistrement.
            pass
    return errors


class RafalesConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            data = _clean(user_input)
            errors = await _validate(self.hass, data)
            if not errors:
                name = data.pop(CONF_NAME)
                return self.async_create_entry(title=name, data=data)
        return self.async_show_form(
            step_id="user",
            data_schema=_schema(self.hass, user_input or {}, with_name=True),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry) -> OptionsFlow:
        return RafalesOptionsFlow()


class RafalesOptionsFlow(OptionsFlow):
    def _choices(self) -> list[selector.SelectOptionDict]:
        """Stations actuellement dans la zone, de la plus ventée à la moins ventée."""
        coordinator = getattr(self.config_entry, "runtime_data", None)
        data = getattr(coordinator, "data", None)
        if data is None:
            return []
        nearby = sorted(
            data.summary.nearby,
            key=lambda n: -max(n.obs.wind_gust or 0, n.obs.wind_avg or 0),
        )
        return [
            selector.SelectOptionDict(
                value=n.obs.uid,
                label=f"{n.obs.name} ({SOURCE_LABELS[n.obs.source]}, {n.distance_km:.0f} km, "
                f"vent {n.obs.wind_avg if n.obs.wind_avg is not None else '?'} km/h)",
            )
            for n in nearby
        ]

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            data = _clean(user_input)
            errors = await _validate(self.hass, data)
            if not errors:
                return self.async_create_entry(data=data)
        current = user_input or {**self.config_entry.data, **self.config_entry.options}
        return self.async_show_form(
            step_id="init",
            data_schema=_schema(self.hass, current, with_name=False, station_choices=self._choices()),
            errors=errors,
        )
