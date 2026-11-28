/*
 * Carte « Rafales Vents Live » pour l'intégration du même nom, dans le style des cartes MyElectricalData
 * (bleu nuit) : en-tête avec l'état des sources, bloc principal (niveau d'alerte, rafale max),
 * tuiles, historique 24 h cliquable et stations les plus ventées.
 *
 *   type: custom:rafales-live-card
 *   entity: binary_sensor.rafales_vents_live_alerte_vent
 *   # facultatif :
 *   title: Vent en direct
 *   theme: v2               # v2 (bleu nuit) | auto (clair ou sombre selon Home Assistant) | ha (thème HA)
 *   font_size: 100          # taille du texte, de 70 à 150 %
 *   show_sources: true      # état des sources dans l'en-tête
 *   show_hero: true         # bloc principal : niveau d'alerte, rafale max, barre jusqu'au seuil
 *   show_tiles: true        # tuiles, chacune masquable : tile_rafale, tile_moyen, tile_direction, tile_stations
 *   tiles_horizontal: false # toutes les tuiles sur une seule ligne, même sur téléphone
 *   show_chart: true        # section « Historique » ; chart_open: true = ouverte au départ (rabattable d'un clic)
 *   historique: 24          # heures dans le graphique
 *   show_stations: true     # section « Stations les plus ventées » ; stations_open: true = ouverte au départ
 *   stations: 8             # nombre de stations dans la liste
 *   show_footer: true       # pied de carte (sources, heure de mise à jour)
 */
const CARD_VERSION = "1.1.0";

const DEFAUTS = {
  title: "",
  theme: "v2",
  font_size: 100,
  show_sources: true,
  show_hero: true,
  show_tiles: true,
  tile_rafale: true,
  tile_moyen: true,
  tile_direction: true,
  tile_stations: true,
  tiles_horizontal: false,
  show_chart: true,
  chart_open: true,
  historique: 24,
  show_stations: true,
  stations_open: true,
  stations: 8,
  show_footer: true,
};

// État replié / déplié des sections, mémorisé dans le navigateur (comme eau-card et gazpar-card)
const PLIS_CLE = "rafales-live-card:sections";

const SCHEMA = [
  { name: "entity", required: true, selector: { entity: { domain: "binary_sensor", integration: "rafales_live" } } },
  { name: "title", selector: { text: {} } },
  { name: "theme", selector: { select: { mode: "dropdown", options: [
    { value: "v2", label: "Style MyElectricalData (bleu nuit)" },
    { value: "auto", label: "Style MyElectricalData, clair ou sombre selon Home Assistant" },
    { value: "ha", label: "Thème Home Assistant (clair ou sombre)" },
  ] } } },
  { name: "font_size", selector: { number: { min: 70, max: 150, step: 5, mode: "slider", unit_of_measurement: "%" } } },
  { name: "show_sources", selector: { boolean: {} } },
  { name: "show_hero", selector: { boolean: {} } },
  { name: "show_tiles", selector: { boolean: {} } },
  { name: "tile_rafale", selector: { boolean: {} } },
  { name: "tile_moyen", selector: { boolean: {} } },
  { name: "tile_direction", selector: { boolean: {} } },
  { name: "tile_stations", selector: { boolean: {} } },
  { name: "tiles_horizontal", selector: { boolean: {} } },
  { name: "show_chart", selector: { boolean: {} } },
  { name: "chart_open", selector: { boolean: {} } },
  { name: "historique", selector: { number: { min: 1, max: 72, step: 1, mode: "slider", unit_of_measurement: "h" } } },
  { name: "show_stations", selector: { boolean: {} } },
  { name: "stations_open", selector: { boolean: {} } },
  { name: "stations", selector: { number: { min: 1, max: 20, step: 1, mode: "slider" } } },
  { name: "show_footer", selector: { boolean: {} } },
];

const LABELS = {
  entity: "Capteur « Alerte vent » de Rafales Vents Live",
  title: "Titre (par défaut : Vent en direct)",
  theme: "Couleurs de la carte",
  font_size: "Taille de la police (100 % = taille d'origine)",
  show_sources: "Afficher l'état des sources dans l'en-tête (Météo-France, Infoclimat, OpenWindMap, FFVL)",
  show_hero: "Afficher le bloc principal (niveau d'alerte, rafale max, barre jusqu'au seuil)",
  show_tiles: "Afficher les tuiles",
  tile_rafale: "Tuile « Rafale max »",
  tile_moyen: "Tuile « Vent moyen max »",
  tile_direction: "Tuile « Direction »",
  tile_stations: "Tuile « Stations »",
  tiles_horizontal: "Tuiles sur une seule ligne, même sur téléphone (plus compact : gagne de la hauteur)",
  show_chart: "Afficher la section « Historique »",
  chart_open: "Section « Historique » ouverte au départ (rabattable d'un clic sur la carte)",
  historique: "Historique affiché",
  show_stations: "Afficher la section « Stations les plus ventées »",
  stations_open: "Section « Stations les plus ventées » ouverte au départ (rabattable d'un clic sur la carte)",
  stations: "Nombre de stations dans la liste",
  show_footer: "Afficher le pied de carte (sources, heure de mise à jour)",
};

const esc = (s) =>
  String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

const nombre = (v) => {
  const n = parseFloat(v);
  return Number.isFinite(n) ? n : null;
};

const fr = (v, dec = 0) =>
  v === null || v === undefined || Number.isNaN(v)
    ? "—"
    : Number(v).toLocaleString("fr-FR", { minimumFractionDigits: dec, maximumFractionDigits: dec });

const POINTS = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSO", "SO", "OSO", "O", "ONO", "NO", "NNO"];
const cardinal = (deg) => (deg === null ? "" : POINTS[Math.round((((deg % 360) + 360) % 360) / 22.5) % 16]);

const ilYa = (iso) => {
  if (!iso) return "";
  const min = Math.round((Date.now() - new Date(iso).getTime()) / 60000);
  if (!Number.isFinite(min)) return "";
  if (min < 1) return "à l'instant";
  if (min < 60) return `il y a ${min} min`;
  const h = Math.floor(min / 60);
  return `il y a ${h} h${min % 60 ? ` ${String(min % 60).padStart(2, "0")}` : ""}`;
};

const NIVEAUX = {
  calme: { label: "Calme", cls: "ok", icon: "mdi:weather-windy" },
  vigilance: { label: "Vigilance", cls: "warn", icon: "mdi:alert-outline" },
  alerte: { label: "Alerte", cls: "bad", icon: "mdi:alert-octagon" },
};

// Rôle de chaque capteur de l'appareil, d'après sa clé de traduction
const ROLES = ["alerte", "niveau", "rafale_max", "vent_moyen_max", "direction", "stations"];

class RafalesLiveCard extends HTMLElement {
  static getStubConfig(hass) {
    const e = Object.values(hass.entities || {}).find(
      (x) => x.platform === "rafales_live" && x.entity_id.startsWith("binary_sensor.")
    );
    return { entity: e?.entity_id || "binary_sensor.rafales_vents_live_alerte_vent" };
  }

  static getConfigForm() {
    return { schema: SCHEMA, computeLabel: (x) => LABELS[x.name] };
  }

  setConfig(config) {
    if (!config.entity) throw new Error("Indiquez « entity » : le capteur Alerte vent de l'intégration Rafales Vents Live");
    this._config = { ...DEFAUTS, ...config };
    // Avant la 1.1.0, « historique: 0 » et « stations: 0 » masquaient la section
    if (Number(config.historique) === 0) this._config = { ...this._config, show_chart: false, historique: 24 };
    if (Number(config.stations) === 0) this._config = { ...this._config, show_stations: false, stations: 8 };
    this._sig = null;
    this._serie = "rafale_max"; // courbe affichée
    this._point = null; // point sélectionné dans le graphique
    this._histo = {}; // entity_id -> [{t: Date, v}]
    this._histoAt = 0;
    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
      this.shadowRoot.addEventListener("click", (ev) => this._clic(ev));
      this.shadowRoot.addEventListener(
        "toggle",
        (ev) => {
          const cle = ev.target.dataset?.pli;
          if (cle) this._memoriserPli(cle, ev.target.open);
        },
        true
      );
    }
    if (this._hass) this._render();
  }

  getCardSize() {
    const c = this._config || DEFAUTS;
    return 1 + (c.show_hero ? 3 : 0) + (c.show_tiles ? 2 : 0) + (c.show_chart ? 3 : 0) + (c.show_stations ? 3 : 0);
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6 };
  }

  set hass(hass) {
    this._hass = hass;
    const ids = Object.values(this._capteurs());
    const sig = `${this._config.theme}|${hass.themes?.darkMode}|${ids.map((id) => hass.states[id]?.last_updated).join("|")}`;
    if (sig === this._sig) return;
    this._sig = sig;
    this._render();
    this._chargerHistorique();
  }

  /* ---------------------------------------------------------------- données */

  // Capteur d'alerte effectif : celui de la configuration, ou, s'il n'existe pas (intégration
  // rajoutée sous un autre nom), le premier capteur d'alerte de l'intégration.
  _alerteId() {
    const h = this._hass;
    const id = this._config.entity;
    if (!h || h.states[id]) return id;
    const repli = Object.values(h.entities || {}).find(
      (e) => e.platform === "rafales_live" && e.translation_key === "alerte" && h.states[e.entity_id]
    );
    return repli ? repli.entity_id : id;
  }

  // { alerte: id, niveau: id, rafale_max: id, ... } : capteurs du même appareil que l'alerte
  _capteurs() {
    const h = this._hass;
    const alerte = this._alerteId();
    const out = { alerte };
    const dev = h?.entities?.[alerte]?.device_id;
    if (!dev) return out;
    for (const e of Object.values(h.entities)) {
      if (e.device_id !== dev || !e.translation_key) continue;
      if (ROLES.includes(e.translation_key) && !(e.translation_key in out)) out[e.translation_key] = e.entity_id;
    }
    return out;
  }

  _etat(role) {
    const id = this._capteurs()[role];
    return id ? this._hass.states[id] : undefined;
  }

  async _chargerHistorique() {
    const c = this._config;
    if (!this._hass?.callWS || !c.show_chart) return;
    // le vent change vite, mais inutile de relire l'historique à chaque mise à jour : toutes les 5 min au plus
    if (Date.now() - this._histoAt < 5 * 60000) return;
    this._histoAt = Date.now();
    const cap = this._capteurs();
    const ids = [cap.rafale_max, cap.vent_moyen_max].filter(Boolean);
    if (!ids.length) return;
    try {
      const res = await this._hass.callWS({
        type: "history/history_during_period",
        start_time: new Date(Date.now() - c.historique * 3600000).toISOString(),
        entity_ids: ids,
        minimal_response: true,
        no_attributes: true,
        significant_changes_only: false,
      });
      const histo = {};
      for (const id of ids) {
        histo[id] = (res?.[id] || [])
          .map((p) => ({ t: new Date((p.lu ?? p.lc ?? 0) * 1000), v: nombre(p.s) }))
          .filter((p) => p.v !== null && !Number.isNaN(p.t.getTime()));
      }
      this._histo = histo;
    } catch (e) {
      this._histo = {};
    }
    this._render();
  }

  /* ---------------------------------------------------------------- sections repliables */

  _plis() {
    if (this._plisCache === undefined) {
      try {
        this._plisCache = JSON.parse(localStorage.getItem(PLIS_CLE) || "{}") || {};
      } catch (e) {
        this._plisCache = {};
      }
    }
    return this._plisCache;
  }

  // Ouverte si le navigateur l'a mémorisée ainsi, sinon selon le réglage « …_open »
  // (un réglage changé dans l'éditeur reprend la main sur ce qui avait été mémorisé)
  _ouvert(cle) {
    const cfg = this._config[`${cle}_open`] !== false;
    const m = this._plis()[cle];
    return m && typeof m === "object" && m.cfg === cfg ? !!m.open : cfg;
  }

  _memoriserPli(cle, open) {
    const plis = this._plis();
    plis[cle] = { cfg: this._config[`${cle}_open`] !== false, open };
    try {
      localStorage.setItem(PLIS_CLE, JSON.stringify(plis));
    } catch (e) {
      /* navigation privée : l'état reste en mémoire */
    }
  }

  _pli(cle, titre, resume, html) {
    return `<details class="pli" data-pli="${cle}"${this._ouvert(cle) ? " open" : ""}>
      <summary><span>${esc(titre)}</span><span class="nb">${resume}</span></summary>
      ${html}
    </details>`;
  }

  /* ---------------------------------------------------------------- actions */

  _clic(ev) {
    const t = ev.target.closest?.("[data-serie],[data-point],[data-entite]");
    if (!t) return;
    if (t.dataset.entite) {
      const e = new Event("hass-more-info", { bubbles: true, composed: true });
      e.detail = { entityId: t.dataset.entite };
      this.dispatchEvent(e);
      return;
    }
    if (t.dataset.serie) {
      this._serie = t.dataset.serie;
      this._point = null;
    } else {
      this._point = Number(t.dataset.point);
    }
    this._render();
  }

  /* ---------------------------------------------------------------- rendu */

  _render() {
    const c = this._config;
    const root = this.shadowRoot;
    if (!root || !this._hass) return;
    const theme = themeClass(c.theme, this._hass);
    const fs = Math.min(150, Math.max(70, Number(c.font_size) || 100)) / 100;
    const alerte = this._hass.states[this._alerteId()];
    if (!alerte) {
      root.innerHTML = `${STYLE}<ha-card class="${theme}" style="--fs:${fs}"><div class="vide">Entité introuvable : ${esc(c.entity)}<br>Choisissez le capteur « Alerte vent » de Rafales Vents Live dans l'éditeur de la carte.</div></ha-card>`;
      return;
    }
    const a = alerte.attributes;
    const stations = this._etat("stations");
    const sa = stations?.attributes || {};
    const tuiles = c.show_tiles ? this._tuiles(a) : [];
    root.innerHTML = `${STYLE}<ha-card class="${theme}" style="--fs:${fs}">
      ${this._entete(sa)}
      ${c.show_hero ? this._principal(alerte, a) : ""}
      ${tuiles.length ? `<div class="tuiles n${tuiles.length}${c.tiles_horizontal ? " ligne" : ""}">${tuiles.join("")}</div>` : ""}
      ${c.show_chart ? this._graphique(a) : ""}
      ${c.show_stations ? this._liste_html(sa, a) : ""}
      ${
        c.show_footer
          ? `<footer>
        <span>Mesures : Météo-France, Infoclimat, OpenWindMap, FFVL</span>
        ${sa.derniere_mise_a_jour ? `<span>Mis à jour ${esc(ilYa(sa.derniere_mise_a_jour))}</span>` : ""}
      </footer>`
          : ""
      }
    </ha-card>`;
  }

  _entete(sa) {
    const titre = this._config.title || "Vent en direct";
    const nb = this._etat("stations")?.state;
    const sous = [sa.rayon_km ? `Rayon ${fr(sa.rayon_km)} km` : "", nb && nb !== "unavailable" ? `${nb} stations` : ""]
      .filter(Boolean)
      .join(" · ");
    const pastilles = ["Météo-France", "Infoclimat", "OpenWindMap", "FFVL"]
      .filter((s) => typeof sa[s] === "string" && !sa[s].startsWith("desactivee"))
      .map((s) => {
        const v = sa[s];
        const ok = v.startsWith("ok");
        const n = ok ? (v.match(/(\d+) station/) || [])[1] : null;
        return `<div class="pill ${ok ? "p-ok" : "p-bad"}" title="${esc(v)}"><span class="dot"></span><span class="pill-l">${esc(s)}</span><span class="pill-v">${
          ok ? esc(n ?? "ok") : "erreur"
        }</span></div>`;
      })
      .join("");
    return `<header>
      <div class="brand">
        <svg viewBox="0 0 32 32" aria-hidden="true"><path class="w1" d="M3 12h15.5a3.5 3.5 0 1 0-3.4-4.3"/><path class="w2" d="M3 17.5h21a3.5 3.5 0 1 1-3.4 4.3"/><path class="w3" d="M3 23h9"/><circle class="live" cx="26.5" cy="7" r="2.6"/></svg>
        <div><div class="title">${esc(titre)}</div>${sous ? `<div class="sub">${esc(sous)}</div>` : ""}</div>
      </div>
      ${this._config.show_sources ? `<div class="pills">${pastilles}</div>` : ""}
    </header>`;
  }

  _principal(alerte, a) {
    const niveau = NIVEAUX[this._etat("niveau")?.state] || (alerte.state === "on" ? NIVEAUX.alerte : NIVEAUX.calme);
    const indispo = alerte.state === "unavailable";
    const rafale = nombre(this._etat("rafale_max")?.state);
    const rAttr = this._etat("rafale_max")?.attributes || {};
    const seuil = nombre(a.seuil_rafale_kmh);
    const sources = Array.isArray(a.sources_en_depassement) ? a.sources_en_depassement : [];
    let detail = "Toutes les stations sous les seuils";
    if (indispo) detail = "Aucune source ne répond";
    else if (niveau.cls === "bad") detail = `Confirmé par ${sources.join(" et ")}`;
    else if (niveau.cls === "warn")
      detail = `${sources.join(", ")} au-dessus d'un seuil · ${a.sources_requises || 2} sources nécessaires pour l'alerte`;
    const part = seuil && rafale !== null ? Math.min(100, (100 * rafale) / (seuil * 1.25)) : 0;
    const marque = seuil ? 80 : null; // le seuil est placé à 80 % de la barre (échelle = seuil × 1,25)
    const etatBarre = seuil && rafale !== null ? (rafale >= seuil ? "bad" : rafale >= seuil * 0.75 ? "warn" : "ok") : "ok";
    return `<div class="hero">
      <div>
        <div class="hero-l">Niveau d'alerte</div>
        <div class="hero-v ${indispo ? "na" : niveau.cls}"><ha-icon icon="${niveau.icon}"></ha-icon>${esc(indispo ? "Indisponible" : niveau.label)}</div>
        <div class="evo">${esc(detail)}</div>
      </div>
      <div class="hero-r" data-entite="${esc(this._capteurs().rafale_max || "")}" title="Détails de la rafale max">
        <div class="big ${etatBarre}">${fr(rafale)}<span>km/h</span></div>
        <div class="hero-p">rafale max${rAttr.station ? ` · ${esc(rAttr.station)}` : ""}</div>
        ${rAttr.source ? `<div class="hero-p">${esc(rAttr.source)}${rAttr.distance_km !== undefined ? `, ${fr(rAttr.distance_km)} km` : ""}</div>` : ""}
      </div>
      ${
        seuil
          ? `<div class="split">
        <div class="bar"><i class="${etatBarre}" style="width:${part.toFixed(1)}%"></i><b style="left:${marque}%"></b></div>
        <div class="split-l"><span>0</span><span class="k-bad">seuil ${fr(seuil)} km/h</span></div>
      </div>`
          : ""
      }
    </div>`;
  }

  _tuiles(a) {
    const moy = this._etat("vent_moyen_max");
    const dir = this._etat("direction");
    const sta = this._etat("stations");
    const raf = this._etat("rafale_max");
    const vMoy = nombre(moy?.state);
    const sMoy = nombre(a.seuil_vent_moyen_kmh);
    const deg = nombre(dir?.state);
    const nbDep = Number(a.nombre_stations_en_depassement) || 0;
    const tuile = (role, label, valeur, unite, note, etat = "ok", extra = "") => {
      const id = this._capteurs()[role];
      const serie = role === "rafale_max" || role === "vent_moyen_max";
      const on = serie && this._config.show_chart && this._serie === role;
      return `<div class="tuile e-${etat}${on ? " on" : ""} cliquable" ${
        serie && this._config.show_chart ? `data-serie="${role}" title="Voir l'historique"` : id ? `data-entite="${esc(id)}"` : ""
      }>
        <div class="tuile-l"><span class="dot"></span>${esc(label)}</div>
        <div class="tuile-v">${valeur}${unite ? `<span>${esc(unite)}</span>` : ""}</div>
        ${extra}
        ${note ? `<div class="tuile-n">${note}</div>` : ""}
      </div>`;
    };
    const etatV = (v, s) => (v === null || !s ? "ok" : v >= s ? "bad" : v >= s * 0.75 ? "warn" : "ok");
    const fleche =
      deg === null
        ? ""
        : `<svg class="boussole" viewBox="0 0 40 40" aria-hidden="true"><circle cx="20" cy="20" r="17"/><path style="transform:rotate(${deg + 180}deg)" d="M20 6l5 14h-10z"/></svg>`;
    const dAttr = dir?.attributes || {};
    const c = this._config;
    const choix = [c.tile_rafale, c.tile_moyen, c.tile_direction, c.tile_stations];
    return [
      tuile(
        "rafale_max",
        "Rafale max",
        fr(nombre(raf?.state)),
        "km/h",
        raf?.attributes?.station ? esc(raf.attributes.station) : "",
        etatV(nombre(raf?.state), nombre(a.seuil_rafale_kmh))
      ),
      tuile(
        "vent_moyen_max",
        "Vent moyen max",
        fr(vMoy),
        "km/h",
        sMoy ? `Seuil : ${fr(sMoy)} km/h` : "",
        etatV(vMoy, sMoy)
      ),
      tuile(
        "direction",
        "Direction",
        deg === null ? "—" : esc(cardinal(deg)),
        deg === null ? "" : `${fr(deg)}°`,
        dAttr.station ? `Vent de ${esc(cardinal(deg))} · ${esc(dAttr.station)}` : "",
        "ok",
        fleche
      ),
      tuile(
        "stations",
        "Stations",
        fr(nombre(sta?.state)),
        "",
        nbDep ? `<b class="t-bad">${nbDep} au-dessus d'un seuil</b>` : "Aucune au-dessus des seuils",
        nbDep ? "warn" : "ok"
      ),
    ].filter((_, i) => choix[i] !== false);
  }

  _graphique(a) {
    const c = this._config;
    const id = this._capteurs()[this._serie];
    const nom = this._serie === "rafale_max" ? "Rafale max" : "Vent moyen max";
    const seuil = nombre(this._serie === "rafale_max" ? a.seuil_rafale_kmh : a.seuil_vent_moyen_kmh);
    const pts = (id && this._histo[id]) || [];
    if (pts.length < 2) {
      return this._pli(
        "chart",
        "Historique",
        `${esc(nom)} · ${c.historique} h`,
        `<div class="chart"><div class="attente">${
          this._histoAt ? "Pas encore assez de mesures enregistrées dans l'historique." : "Chargement de l'historique…"
        }</div></div>`
      );
    }
    const W = 600;
    const H = 140;
    const debut = Date.now() - c.historique * 3600000;
    const vals = pts.map((p) => p.v);
    const vmax = Math.max(...vals);
    // le seuil n'est tracé que s'il reste lisible (pas 5 fois au-dessus des mesures)
    const seuilVisible = seuil !== null && seuil <= Math.max(vmax, 1) * 5;
    const hi = Math.max(vmax, seuilVisible ? seuil : 0, 10) * 1.12;
    const X = (t) => 18 + ((Math.max(t.getTime(), debut) - debut) / (Date.now() - debut)) * (W - 36);
    const Y = (v) => H - 10 - (v / hi) * (H - 24);
    // escalier : la valeur reste la même jusqu'à la mesure suivante
    const coords = [];
    pts.forEach((p, i) => {
      if (i) coords.push(`${X(p.t).toFixed(1)},${Y(pts[i - 1].v).toFixed(1)}`);
      coords.push(`${X(p.t).toFixed(1)},${Y(p.v).toFixed(1)}`);
    });
    coords.push(`${(W - 18).toFixed(1)},${Y(pts[pts.length - 1].v).toFixed(1)}`);
    const ligne = coords.join(" ");
    const aire = `${X(pts[0].t).toFixed(1)},${H - 10} ${ligne} ${(W - 18).toFixed(1)},${H - 10}`;
    // un point par heure au plus, pour garder des cibles cliquables
    const repere = [];
    let derniereHeure = null;
    pts.forEach((p, i) => {
      const hKey = Math.floor(p.t.getTime() / 3600000);
      if (hKey !== derniereHeure || i === pts.length - 1) repere.push(i);
      derniereHeure = hKey;
    });
    const pic = pts.reduce((m, p, i) => (p.v > pts[m].v ? i : m), 0);
    const sel = this._point !== null && this._point < pts.length ? this._point : pic;
    const p = pts[sel];
    const etatPt = (v) => (seuil === null ? "ok" : v >= seuil ? "bad" : v >= seuil * 0.75 ? "warn" : "ok");
    const heures = [];
    const pas = c.historique <= 12 ? 3 : c.historique <= 24 ? 6 : 12;
    for (let h = Math.ceil(debut / (pas * 3600000)) * pas * 3600000; h <= Date.now(); h += pas * 3600000) {
      heures.push(`<span style="left:${((100 * X(new Date(h))) / W).toFixed(2)}%">${new Date(h).getHours()} h</span>`);
    }
    return this._pli("chart", "Historique", `${esc(nom)} · pic ${fr(pts[pic].v)} km/h sur ${c.historique} h`, `<div class="chart">
      <div class="chart-h"><span>${esc(nom)} · ${c.historique} h (km/h)</span>
        <span class="sel">${esc(p.t.toLocaleString("fr-FR", { weekday: "short", hour: "2-digit", minute: "2-digit" }))} : <b>${fr(p.v)} km/h</b>${
      sel === pic ? " · pic" : ""
    }</span></div>
      <div class="trace">
        <svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" aria-hidden="true">
          ${seuilVisible ? `<line class="seuil" x1="0" x2="${W}" y1="${Y(seuil).toFixed(1)}" y2="${Y(seuil).toFixed(1)}"/>` : ""}
          <polygon class="aire" points="${aire}"/>
          <polyline class="courbe" points="${ligne}"/>
        </svg>
        ${seuilVisible ? `<span class="seuil-t" style="top:${((100 * Y(seuil)) / H).toFixed(2)}%">seuil ${fr(seuil)}</span>` : ""}
        ${repere
          .map(
            (i) =>
              `<i class="pt ${etatPt(pts[i].v)}${i === sel ? " on" : ""}" data-point="${i}" style="left:${((100 * X(pts[i].t)) / W).toFixed(2)}%;top:${(
                (100 * Y(pts[i].v)) /
                H
              ).toFixed(2)}%"></i>`
          )
          .join("")}
      </div>
      <div class="heures">${heures.join("")}</div>
    </div>`);
  }

  _liste_html(sa, a) {
    const proches = Array.isArray(sa.stations_proches) ? sa.stations_proches : [];
    if (!proches.length) return "";
    const vmax = (s) => Math.max(nombre(s.rafale_kmh) ?? -1, nombre(s.vent_moyen_kmh) ?? -1);
    const tri = [...proches].sort((x, y) => vmax(y) - vmax(x)).slice(0, Math.max(1, Number(this._config.stations) || 8));
    const sR = nombre(a.seuil_rafale_kmh);
    const sM = nombre(a.seuil_vent_moyen_kmh);
    const etat = (s) => {
      const r = nombre(s.rafale_kmh);
      const m = nombre(s.vent_moyen_kmh);
      if ((r !== null && sR && r >= sR) || (m !== null && sM && m >= sM)) return "bad";
      if ((r !== null && sR && r >= sR * 0.75) || (m !== null && sM && m >= sM * 0.75)) return "warn";
      return "ok";
    };
    return this._pli("stations", "Stations les plus ventées", `${tri.length} sur ${proches.length} proches`, `<div class="rows">${tri
        .map(
          (s) => `<div class="row e-${etat(s)}"><span class="dot"></span><span class="row-n">${esc(s.station)}</span><span class="row-v">${
            nombre(s.rafale_kmh) !== null ? `${fr(nombre(s.rafale_kmh))}<small> raf.</small>` : `${fr(nombre(s.vent_moyen_kmh))}<small> moy.</small>`
          }</span><span class="row-s">${esc(s.source)} · ${fr(nombre(s.distance_km))} km${
            nombre(s.rafale_kmh) !== null && nombre(s.vent_moyen_kmh) !== null ? ` · moyen ${fr(nombre(s.vent_moyen_kmh))} km/h` : ""
          }</span></div>`
        )
        .join("")}</div>`);
  }
}

const themeClass = (theme, hass) => {
  const clair = hass?.themes?.darkMode === false;
  if (theme === "ha") return `th-ha${clair ? " light" : ""}`;
  if (theme === "auto") return `th-v2${clair ? " light" : ""}`;
  return "th-v2";
};

const STYLE_BASE = `<style>
:host {
  --med-bg: #1a2434; --med-surface: #212d40; --med-line: #2f3d55;
  --med-text: #e7edf5; --med-muted: #8fa0b8;
  --med-green: #96d21f; --med-blue: #1d93e3;
  --vent-ok: #5fcf8a; --vent-warn: #f5b82e; --vent-bad: #ee4a4a;
}
ha-card { display: block; background: var(--med-bg); color: var(--med-text); border: 1px solid var(--med-line);
  border-radius: 18px; overflow: hidden; font-variant-numeric: tabular-nums; container-type: inline-size; padding-bottom: 12px; }
header { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 16px 18px 8px; flex-wrap: wrap; }
.brand { display: flex; align-items: center; gap: 10px; min-width: 0; }
.brand svg { width: 34px; height: 34px; fill: none; flex: none; }
.brand .w1, .brand .w2, .brand .w3 { stroke: var(--med-accent, var(--med-blue)); stroke-width: 2.4; stroke-linecap: round; }
.brand .w2 { stroke: var(--med-green); }
.brand .live { fill: var(--vent-bad); }
.title { font-size: 1.15rem; font-weight: 700; letter-spacing: .2px; }
.sub { font-size: .78rem; color: var(--med-muted); }
.pills { display: flex; gap: 8px; flex-wrap: wrap; }
.pill { display: flex; align-items: center; gap: 6px; padding: 5px 10px; border-radius: 999px;
  background: var(--med-surface); border: 1px solid var(--med-line); font-size: .78rem; }
.pill-l { color: var(--med-muted); }
.pill-v { font-weight: 600; }
.dot { width: 9px; height: 9px; border-radius: 50%; display: inline-block; background: var(--med-muted); flex: none; }
.p-ok .dot, .e-ok .dot { background: var(--vent-ok); }
.p-bad .dot, .e-bad .dot { background: var(--vent-bad); }
.e-warn .dot { background: var(--vent-warn); }
.p-bad .pill-v { color: var(--vent-bad); }

.hero { margin: 4px 12px 0; padding: 16px; border-radius: 14px; background: var(--med-surface);
  border: 1px solid var(--med-line); display: grid; grid-template-columns: 1fr auto; gap: 6px 16px; }
.hero-l { color: var(--med-muted); font-size: .85rem; }
.hero-v { display: flex; align-items: center; gap: 8px; font-size: 2.1rem; font-weight: 700; line-height: 1.15; margin-top: 2px; }
.hero-v ha-icon { --mdc-icon-size: 1.9rem; }
.hero-v.ok { color: var(--vent-ok); } .hero-v.warn { color: var(--vent-warn); } .hero-v.bad { color: var(--vent-bad); } .hero-v.na { color: var(--med-muted); }
.hero-r { text-align: right; align-self: center; cursor: pointer; }
.big { font-size: 2rem; font-weight: 700; color: var(--med-accent, var(--med-blue)); line-height: 1.1; white-space: nowrap; }
.big span { font-size: .9rem; font-weight: 500; color: var(--med-muted); margin-left: 4px; }
.big.warn { color: var(--vent-warn); } .big.bad { color: var(--vent-bad); }
.hero-p { font-size: .75rem; color: var(--med-muted); margin-top: 4px; max-width: 220px; margin-left: auto; }
.evo { font-size: .8rem; font-weight: 500; margin-top: 4px; color: var(--med-muted); }
.t-bad { color: var(--vent-bad); font-weight: 600; }
.split { grid-column: 1 / -1; margin-top: 8px; }
.bar { position: relative; height: 8px; border-radius: 6px; background: var(--med-line); }
.bar i { display: block; height: 100%; border-radius: 6px; background: var(--vent-ok); transition: width .4s; }
.bar i.warn { background: var(--vent-warn); } .bar i.bad { background: var(--vent-bad); }
.bar b { position: absolute; top: -3px; bottom: -3px; width: 2px; background: var(--vent-bad); border-radius: 1px; }
.split-l { position: relative; display: flex; justify-content: space-between; font-size: .72rem; margin-top: 6px; color: var(--med-muted); }
.split-l .k-bad { position: absolute; left: 80%; transform: translateX(-50%); color: var(--vent-bad); white-space: nowrap; }

.tuiles { display: grid; grid-template-columns: repeat(2, 1fr); gap: 8px; margin: 10px 12px 0; }
.tuiles.n1 { grid-template-columns: 1fr; }
@container (min-width: 620px) {
  .tuiles.n3 { grid-template-columns: repeat(3, 1fr); }
  .tuiles.n4 { grid-template-columns: repeat(4, 1fr); }
}
/* Tuiles sur une seule ligne (tiles_horizontal) : plus compactes, sans les notes */
.tuiles.ligne { gap: 6px; }
.tuiles.ligne.n3 { grid-template-columns: repeat(3, 1fr); }
.tuiles.ligne.n4 { grid-template-columns: repeat(4, 1fr); }
.tuiles.ligne .tuile { padding: 8px 10px; }
.tuiles.ligne .tuile-v { font-size: 1.1rem; }
.tuiles.ligne .tuile-n, .tuiles.ligne .boussole { display: none; }
.tuile { position: relative; padding: 12px; border-radius: 12px; border: 1px solid var(--med-line); min-width: 0; }
.tuile.cliquable { cursor: pointer; }
.tuile.cliquable:hover { border-color: var(--med-muted); }
.tuile.on { border-color: var(--med-accent, var(--med-blue)); background: var(--med-surface); }
.tuile-l { display: flex; align-items: center; gap: 6px; font-size: .78rem; color: var(--med-muted); }
.tuile-l .dot { width: 7px; height: 7px; }
.tuile-v { font-size: 1.35rem; font-weight: 700; margin-top: 2px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.tuile-v span { font-size: .85rem; font-weight: 500; color: var(--med-muted); margin-left: 4px; }
.tuile.e-bad .tuile-v { color: var(--vent-bad); } .tuile.e-warn .tuile-v { color: var(--vent-warn); }
.tuile-n { font-size: .72rem; color: var(--med-muted); margin-top: 4px; overflow: hidden; text-overflow: ellipsis; }
.boussole { position: absolute; top: 10px; right: 10px; width: 34px; height: 34px; }
.boussole circle { fill: none; stroke: var(--med-line); stroke-width: 2; }
.boussole path { fill: var(--med-accent, var(--med-blue)); transform-origin: 20px 20px; transition: transform .6s; }

.chart { margin: 14px 12px 0; }
details.pli .chart { margin: 4px 10px 10px; }
.chart-h { display: flex; justify-content: space-between; gap: 8px; flex-wrap: wrap; font-size: .82rem; color: var(--med-muted); margin: 0 4px 6px; }
.chart-h .sel b { color: var(--med-text); }
.trace { position: relative; height: 130px; }
.chart svg { position: absolute; inset: 0; width: 100%; height: 100%; display: block; overflow: visible; }
.chart .courbe { fill: none; stroke: var(--med-accent, var(--med-blue)); stroke-width: 2.2; vector-effect: non-scaling-stroke; stroke-linejoin: round; }
.chart .aire { fill: color-mix(in srgb, var(--med-accent, var(--med-blue)) 14%, transparent); }
.chart .seuil { stroke: var(--vent-bad); stroke-width: 1; stroke-dasharray: 5 4; vector-effect: non-scaling-stroke; opacity: .7; }
.seuil-t { position: absolute; left: 2px; transform: translateY(-115%); color: var(--vent-bad); font-size: .66rem; opacity: .85; }
.pt { position: absolute; width: 8px; height: 8px; border-radius: 50%; transform: translate(-50%, -50%); cursor: pointer;
  background: var(--med-bg); border: 2px solid var(--vent-ok); }
.pt.warn { border-color: var(--vent-warn); } .pt.bad { border-color: var(--vent-bad); }
.pt.on { width: 12px; height: 12px; background: var(--med-accent, var(--med-blue)); border-color: var(--med-text); }
.heures { position: relative; height: 16px; margin-top: 4px; }
.heures span { position: absolute; transform: translateX(-50%); font-size: .66rem; color: var(--med-muted); white-space: nowrap; }
.attente { font-size: .8rem; color: var(--med-muted); border-top: 1px dashed var(--med-line); padding: 10px 4px 0; }

details.pli { margin: 12px 12px 0; border: 1px solid var(--med-line); border-radius: 12px; }
details.pli summary { list-style: none; cursor: pointer; display: flex; justify-content: space-between; align-items: center;
  padding: 10px 12px; font-size: .85rem; user-select: none; }
details.pli summary::-webkit-details-marker { display: none; }
details.pli summary::after { content: "›"; font-size: 1.2rem; color: var(--med-muted); transform: rotate(90deg); transition: transform .2s; margin-left: 8px; }
details.pli[open] summary::after { transform: rotate(-90deg); }
details.pli summary .nb { margin-left: auto; color: var(--med-muted); font-size: .78rem; }
.rows { border-top: 1px solid var(--med-line); padding: 4px 12px 8px; }
.row { display: grid; grid-template-columns: auto 1fr auto; gap: 2px 8px; align-items: center; padding: 7px 0; font-size: .8rem;
  border-bottom: 1px solid var(--med-line); }
.row:last-child { border-bottom: none; }
.row .dot { width: 7px; height: 7px; }
.row-n { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.row-v { font-weight: 600; text-align: right; white-space: nowrap; }
.row-v small { font-weight: 500; color: var(--med-muted); }
.row-s { grid-column: 2 / -1; font-size: .7rem; color: var(--med-muted); }
.row.e-bad .row-v { color: var(--vent-bad); } .row.e-warn .row-v { color: var(--vent-warn); }

footer { display: flex; justify-content: space-between; gap: 8px; flex-wrap: wrap; margin: 12px 18px 0; font-size: .72rem; color: var(--med-muted); }
.vide { padding: 18px; color: var(--med-muted); }

ha-card.th-ha {
  --med-accent: var(--primary-color, #1d93e3);
  --med-bg: var(--ha-card-background, var(--card-background-color, #fff));
  --med-surface: color-mix(in srgb, var(--primary-text-color, #000) 5%, transparent);
  --med-line: var(--divider-color, rgba(127, 127, 127, .25));
  --med-text: var(--primary-text-color, #1f2937);
  --med-muted: var(--secondary-text-color, #6b7280);
  --vent-ok: var(--success-color, #43a047); --vent-warn: var(--warning-color, #ffa600); --vent-bad: var(--error-color, #db4437);
  border-radius: var(--ha-card-border-radius, 12px);
  border: var(--ha-card-border-width, 1px) solid var(--ha-card-border-color, var(--divider-color, #e0e0e0));
}
ha-card.th-ha.light { --med-green: #4c8a0b; }
ha-card.th-v2.light {
  --med-bg: #ffffff; --med-surface: #f2f5f9; --med-line: #dbe2ec;
  --med-text: #1a2434; --med-muted: #5b6b82;
  --med-green: #4c8a0b; --med-blue: #1673b8;
  --vent-ok: #1d8a4b; --vent-warn: #b77d00; --vent-bad: #c62828;
  box-shadow: 0 1px 3px rgba(26, 36, 52, .08);
}
@container (max-width: 440px) {
  .hero { grid-template-columns: 1fr; }
  .hero-v { font-size: 1.8rem; }
  .hero-r { text-align: left; }
  .hero-p { margin-left: 0; max-width: none; }
}
@media (prefers-reduced-motion: reduce) { * { transition: none !important; } }
</style>`;
// Variable --fs (réglage « taille du texte ») : sans réglage elle vaut 1 et rien ne change.
const STYLE = STYLE_BASE.replace(/(-?\d*\.?\d+)rem/g, "calc($1rem * var(--fs, 1))");

if (!customElements.get("rafales-live-card")) {
  customElements.define("rafales-live-card", RafalesLiveCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "rafales-live-card",
    name: "Rafales Vents Live",
    description: "Vent et rafales mesurés en temps réel : niveau d'alerte, rafale max, direction, historique et stations",
    preview: true,
    documentationURL: "https://github.com/Marlboro62/ha-rafales-vents-live",
  });
  console.info(`%c RAFALES-LIVE-CARD %c ${CARD_VERSION} `, "background:#1d93e3;color:#fff", "");
}
