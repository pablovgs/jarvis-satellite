#pragma once

// ============================================================================
// Configuration reseau & secrets — EXEMPLE PUBLIC (versionne sur GitHub)
// Copie ce fichier en "include/secrets.h" et renseigne tes vraies valeurs.
// Le fichier "include/secrets.h" est ignore par Git (.gitignore).
// ============================================================================

#define WIFI_SSID             "TON_NOM_WIFI"
#define WIFI_PASSWORD         "TON_MOT_DE_PASSE_WIFI"

// Serveur Jarvis (listener LAN dedie aux satellites, port 8791 par defaut)
#define JARVIS_WS_HOST        "192.168.1.XX"
#define JARVIS_WS_PORT        8791
#define JARVIS_WS_PATH        "/satellite"

// Identifiant et token du satellite (doivent correspondre a config.yaml -> satellites[])
#define JARVIS_SATELLITE_ID    "s3-jarvis-node"
#define JARVIS_SATELLITE_TOKEN "REMPLACER_PAR_TON_TOKEN_SATELLITE"
