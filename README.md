<p>
  ☕ <strong>Si cette intégration vous est utile, vous pouvez soutenir le projet :</strong>
</p>

<div style="white-space: nowrap; line-height: 0;">
  <a
    href="https://www.buymeacoffee.com/Marlboro62"
    target="_blank"
    rel="noopener noreferrer"
    style="display: inline-block; text-decoration: none; vertical-align: middle;"
  ><img
    src="https://img.buymeacoffee.com/button-api/?text=Offrir%20un%20caf%C3%A9&emoji=%E2%98%95&slug=Marlboro62&button_colour=FF5F5F&font_colour=ffffff&font_family=Cookie&outline_colour=000000&coffee_colour=FFDD00"
    alt="Offrir un café sur Buy Me a Coffee"
    height="45"
    style="display: block; border: 0;"
  ></a>&nbsp;&nbsp;<a
    href="https://ko-fi.com/M4M2QL45X"
    target="_blank"
    rel="noopener noreferrer"
    style="display: inline-block; text-decoration: none; vertical-align: middle;"
  ><img
    src="https://storage.ko-fi.com/cdn/kofi6.png?v=6"
    alt="Soutenir le projet sur Ko-fi"
    height="45"
    style="display: block; border: 0;"
  ></a>
</div>


# Rafales Vents Live

[![Release](https://img.shields.io/github/v/release/Marlboro62/ha-rafales-vents-live)](https://github.com/Marlboro62/ha-rafales-vents-live/releases)
[![HACS Default](https://img.shields.io/badge/HACS-Default-41BDF5.svg)](https://hacs.xyz/)
[![Marketplace Default](https://img.shields.io/badge/Marketplace-Default-41BDF5.svg)](https://www.home-assistant.io/integrations/marketplace/)
[![Licence](https://img.shields.io/github/license/Marlboro62/ha-rafales-vents-live)](LICENSE)
[![Home Assistant 2024.11+](https://img.shields.io/badge/Home%20Assistant-2024.11%2B-41BDF5.svg)](https://www.home-assistant.io/)

[![CI](https://img.shields.io/github/actions/workflow/status/Marlboro62/ha-rafales-vents-live/validate.yml?branch=main&label=CI)](https://github.com/Marlboro62/ha-rafales-vents-live/actions/workflows/validate.yml)
[![Activité des commits](https://img.shields.io/github/commit-activity/y/Marlboro62/ha-rafales-vents-live)](https://github.com/Marlboro62/ha-rafales-vents-live/commits/main)

<img src="custom_components/rafales_live/brand/icon@2x.png" alt="Icône Rafales Vents Live" width="128">

Intégration Home Assistant qui affiche le **vent et les rafales mesurés en temps réel** autour de chez vous, en France. Elle déclenche une **alerte** quand le vent dépasse vos seuils.

Météo-France publie surtout des *prévisions* de vent. Rafales Vents Live lit les **mesures réelles** des stations et croise plusieurs réseaux. Une station en panne ne suffit donc pas à déclencher une fausse alerte.

| Source | Réseau | Clé | Fréquence |
|---|---|---|---|
| **OpenWindMap** | Balises Pioupiou / OpenWindMap | aucune | ~4 min |
| **Météo-France** | Stations officielles (paquet 6 min) — **vent moyen seulement** | clé API gratuite | 6 min |
| **Infoclimat** | Stations StatIC + officielles | jeton gratuit | horaire |
| **FFVL** | Balises des sites de vol libre (open data data.gouv.fr) | aucune | 5 min |

> Windy, Windguru, Winds-up et Meteociel ne sont pas pris en charge. Ils n'ont pas d'API publique pour les observations, et Meteociel reprend surtout les données Météo-France, déjà incluses.

## Ce que l'intégration crée

| Entité | Rôle |
|---|---|
| `binary_sensor.…_alerte_vent` | **Allumé** quand le dépassement est confirmé par assez de sources |
| `sensor.…_niveau_d_alerte` | `calme` / `vigilance` (une source dépasse) / `alerte` (confirmé) |
| `sensor.…_rafale_max` | Plus forte rafale dans la zone (km/h), avec la station, la source et la distance en attributs |
| `sensor.…_vent_moyen_max` | Plus fort vent moyen dans la zone (km/h) |
| `sensor.…_direction_du_vent` | Direction à la station la plus ventée |
| `sensor.…_rafale_max_<source>` | Rafale max par source, pour comparer les réseaux (pas pour Météo-France, sans rafales) |
| `sensor.…_stations_dans_la_zone` | Diagnostic : nombre de stations et état de chaque source |
| `geo_location.*` | Un point par station, à afficher sur une carte |

### Comment l'alerte est décidée

1. On garde les stations **dans le cercle** choisi et dont la mesure a **moins de 90 min** (réglable).
   Les stations de la liste **« Stations à ignorer »** sont écartées. Exemple : la tour Eiffel, qui mesure le vent à plus de 300 m de hauteur et dépasse souvent les seuils pour rien.
2. Une station est « en dépassement » si sa rafale ≥ seuil de rafale **ou** si son vent moyen ≥ seuil de vent moyen.
3. **Vigilance** : au moins une station est en dépassement.
4. **Alerte** : des stations d'au moins *N* **sources différentes** sont en dépassement (*N* = 2 par défaut). Si moins de *N* sources répondent, *N* est ramené à ce nombre. Avec OpenWindMap seul, une seule source suffit donc.

## Installation

### Avec le Marketplace (recommandé)
1. Dans le **Marketplace** de Home Assistant (HACS avant la 2026.11), cherchez **Rafales Vents Live** et installez-la.
2. Redémarrez Home Assistant.

Si l'intégration n'apparaît pas encore dans la recherche : menu ⋮ → **Dépôts personnalisés** → `https://github.com/Marlboro62/ha-rafales-vents-live`, catégorie **Intégration**.

### À la main
Copiez `custom_components/rafales_live` dans le dossier `config/custom_components/` de Home Assistant, puis redémarrez.

### Configuration
**Paramètres → Appareils et services → Ajouter une intégration → Rafales Vents Live**. Choisissez le point et le rayon sur la carte, les seuils, puis les clés des sources. Tout reste modifiable ensuite avec le bouton **Configurer**.

## Obtenir les clés (gratuites)

- **Météo-France** : créez un compte sur [portail-api.meteofrance.fr](https://portail-api.meteofrance.fr). Abonnez-vous à l'API **« Package Observations » version v1** (et non « Données d'observation »), puis générez une **clé API** (type *API Key*, pas *OAuth2*) et collez-la dans l'intégration.
- **Infoclimat** : connectez-vous sur [infoclimat.fr/opendata](https://www.infoclimat.fr/opendata/) et générez un jeton. Le jeton est lié à une **adresse IP** : générez-le pour l'IP publique de votre Home Assistant. Choisissez ensuite les stations proches de chez vous. Leur identifiant figure dans l'adresse de la page de la station, par exemple `000DD` ou `07015`.
- **FFVL** : rien à faire. Les balises sont publiées en open data sur [data.gouv.fr](https://www.data.gouv.fr/datasets/reseau-de-balises-meteo-de-la-ffvl-federation-francaise-de-vol-libre), sans clé (Licence Ouverte Etalab). Elles sont surtout en montagne et sur le littoral : vérifiez qu'il y en a près de chez vous sur [balisemeteo.com](https://www.balisemeteo.com).
- **OpenWindMap** : rien à faire. Les données sont sous licence ouverte, avec attribution aux contributeurs d'OpenWindMap.

## Carte Lovelace « Rafales Vents Live »

L'intégration fournit sa propre carte, chargée automatiquement : rien à installer en plus. Dans un tableau de bord, choisissez **Ajouter une carte → « Rafales Vents Live »**, ou en YAML :

```yaml
type: custom:rafales-live-card
entity: binary_sensor.rafales_vents_live_alerte_vent
```

Elle reprend le style bleu nuit des cartes MyElectricalData. On y trouve :
- l'état de chaque source avec son nombre de stations ;
- le niveau d'alerte et la rafale max avec une barre jusqu'au seuil ;
- quatre tuiles : rafale max, vent moyen max, direction avec boussole, stations ;
- l'historique sur 24 h, où l'on clique sur la tuile Rafale ou Vent moyen, puis sur un point ;
- la liste des stations les plus ventées.

🎮 **[Essayer la démo en ligne](https://marlboro62.github.io/ha-rafales-vents-live/docs/demo.html)** : la vraie carte avec des données simulées (calme, vigilance, alerte ; bleu nuit ou clair).

| Option | Défaut | Description |
|---|---|---|
| `entity` | — | Le capteur **Alerte vent** de l'intégration. Son nom dépend du nom donné à l'intégration : `binary_sensor.rafales_vents_live_alerte_vent` par défaut. S'il n'existe pas, la carte prend automatiquement le capteur d'alerte de l'intégration. |
| `title` | `Vent en direct` | Titre de la carte |
| `theme` | `v2` | `v2` : style MyElectricalData (bleu nuit) ; `auto` : bleu nuit ou clair selon Home Assistant ; `ha` : thème Home Assistant |
| `font_size` | `100` | Taille de la police, de 70 à 150 % |
| `show_sources` | `true` | État des sources dans l'en-tête |
| `show_hero` | `true` | Bloc principal : niveau d'alerte, rafale max, barre jusqu'au seuil |
| `show_tiles` | `true` | Les tuiles |
| `tile_rafale` / `tile_moyen` / `tile_direction` / `tile_stations` | `true` | Chaque tuile séparément |
| `tiles_horizontal` | `false` | Toutes les tuiles sur une seule ligne, même sur téléphone, plus compactes (gagne de la hauteur) |
| `show_chart` | `true` | Section **Historique** |
| `chart_open` | `true` | Section Historique ouverte au départ (rabattable d'un clic, état mémorisé dans le navigateur) |
| `historique` | `24` | Heures dans le graphique |
| `show_stations` | `true` | Section **Stations les plus ventées** |
| `stations_open` | `true` | Section ouverte au départ (rabattable d'un clic, état mémorisé dans le navigateur) |
| `stations` | `8` | Nombre de stations dans la liste |
| `show_footer` | `true` | Pied de carte (sources, heure de mise à jour) |

Tout se règle aussi dans l'**éditeur visuel** de la carte.

Exemple compact :

```yaml
type: custom:rafales-live-card
entity: binary_sensor.rafales_vents_live_alerte_vent
show_hero: false
tiles_horizontal: true
stations_open: false
```

| Calme | Alerte |
| --- | --- |
| <img src="https://raw.githubusercontent.com/Marlboro62/ha-rafales-vents-live/main/images/carte-calme.png" alt="Calme" width="300"> | <img src="https://raw.githubusercontent.com/Marlboro62/ha-rafales-vents-live/main/images/carte-alerte.png" alt="Alerte" width="300"> |

*Aperçus réalisés avec la démo et des valeurs fictives.*

## Carte de tableau de bord (cartes intégrées à Home Assistant)

Le fichier [`examples/carte_tableau_de_bord.yaml`](examples/carte_tableau_de_bord.yaml) contient une carte prête à coller : tuile d'alerte, chiffres clés, carte des stations (`geo_location_sources: rafales_live`) et historique sur 24 h.

## Notification sur le téléphone

Importez le blueprint [`blueprints/automation/rafales_live/alerte_vent.yaml`](blueprints/automation/rafales_live/alerte_vent.yaml) : **Paramètres → Automatisations → Blueprints → Importer**, avec l'URL GitHub du fichier. Créez ensuite une automatisation à partir de lui. Vous recevez la rafale la plus forte, la station et les sources qui confirment.

## Limites connues

- Les quatre sources ont été vérifiées sur des données réelles le 28/11/2026. L'open data Météo-France ne contient **aucune rafale** (champs `fxi10` et `fxi` vides pour toutes les stations) : Météo-France compte dans l'alerte par son vent moyen, les rafales viennent d'Infoclimat, d'OpenWindMap et de la FFVL. Si une source affiche `erreur` dans le capteur *Stations dans la zone*, ouvrez une issue avec le message.
- Le paquet Météo-France couvre toute la France à chaque requête (une requête toutes les 5 min, bien sous la limite de l'API).

## Développement

Les tests de la logique (lecture des sources, calcul de l'alerte) n'ont besoin que de Python :

```bash
python -m unittest discover -s tests -v
```

## Licence

[AGPL-3.0](LICENSE) © 2026 Marlboro62
