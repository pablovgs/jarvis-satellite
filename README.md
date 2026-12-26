# Jarvis Satellite

Un satellite vocal ESP32-S3 pour un assistant maison, et **My Scent**, un moteur qui recommande un parfum selon la météo et l'occasion.

![Vue éclatée du boîtier](docs/boitier.png)

> **Projet en pause.** Le dialogue réseau avec le serveur est écrit. La capture du micro et la lecture du son ne sont pas encore intégrées au firmware principal.

## Origine

Le satellite se connecte à **[jarvis-assistant-vocal](https://github.com/sosoj92/jarvis-assistant-vocal)** de sosoj92 (licence MIT), que j'utilise comme serveur. Ce dépôt ne contient que mes ajouts, pas le code du serveur.

## Contenu

| Dossier | Contenu |
| --- | --- |
| `firmware/` | Wi-Fi, WebSocket, authentification, états affichés par la LED (C++, PlatformIO) |
| `test-bouton-audio/` | Test isolé du bouton lumineux et de l'ampli I2S |
| `boitier/` | Boîtier imprimable sans vis (OpenSCAD et STL) |
| `my_scent/` | Moteur de recommandation et outils pour Jarvis (Python, SQLite) |

## My Scent

Chaque parfum reçoit un score calculé à partir de quatre critères :

| Critère | Poids |
| --- | --- |
| Occasion | 35 % |
| Préférences personnelles (coût, préservation) | 35 % |
| Température | 20 % |
| Météo | 10 % |

Un parfum porté récemment perd des points, pour varier. Le calcul est fait en Python ; le modèle de langage sert seulement à formuler la réponse et à compléter la fiche d'un nouveau parfum.

`engine.py` et `layering.py` fonctionnent seuls. `advisor.py`, `enrichment.py` et `jarvis_tool.py` ont besoin du serveur Jarvis.

```bash
python -m my_scent.demo.create_db
python -m my_scent.engine --temperature 30 --weather soleil --occasion cours
```

Tests :

```bash
pip install pytest
python -m pytest
```

## Firmware

Matériel : ESP32-S3 N16R8, micro INMP441, ampli MAX98357A, haut-parleur 4 Ω 3 W, bouton lumineux 16 mm.

```bash
cd firmware
cp include/secrets.example.h include/secrets.h    # Wi-Fi et jeton du satellite
pio run --target upload
```

| Signal | GPIO |
| --- | --- |
| Ampli : BCLK / LRC / DIN | 7 / 15 / 16 |
| Bouton / LED du bouton | 10 / 11 |

Les GPIO 35 à 37 sont réservées à la PSRAM sur ce modèle.
