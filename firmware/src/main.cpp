#include <Arduino.h>
#include <WiFi.h>
#include <WebSocketsClient.h>
#include <ArduinoJson.h>
#include <esp_heap_caps.h>

#if __has_include("secrets.h")
#include "secrets.h"
#else
#include "secrets.example.h"
#endif

// ============================================================================
// Broches materielles (ESP32-S3-N16R8 — PCB 2025-V1.4)
// ============================================================================
static constexpr uint8_t PIN_BOOT_BTN    = 0;   // Bouton BOOT integre (simulation bouton externe)
static constexpr uint8_t PIN_EXT_BTN     = 10;  // Futur bouton lumineux externe (GPIO 10)
static constexpr uint8_t PIN_EXT_BTN_LED = 11;  // Future LED 3-6V R du bouton (GPIO 11 PWM)
static constexpr uint8_t PIN_ONBOARD_RGB = 48;  // LED RGB WS2812B integree

// ============================================================================
// Etats du satellite (conformes a ARCHITECTURE.md et core/satellite.py)
// ============================================================================
enum class SatelliteState {
    BOOT,
    WIFI_CONNECTING,
    WS_CONNECTING,
    IDLE,               // "veille"     -> MY SCENT • NORMAL
    CAPTURING,          // "ecoute"     -> MY SCENT • LISTENING
    SENDING,
    WAITING_RESPONSE,   // "reflexion"  -> MY SCENT • THINKING
    PLAYING,            // "parole"     -> MY SCENT • ANSWERING
    ERROR               // "erreur"     -> MY SCENT • ERROR
};

static SatelliteState currentState = SatelliteState::BOOT;
static WebSocketsClient wsClient;
static bool wsAuthenticated = false;
static String assignedRoom = "";

// RingBuffer Audio en PSRAM Octal (512 Ko = ~10.9 s d'audio PCM 24 kHz 16-bit)
static constexpr size_t AUDIO_RINGBUF_SIZE = 512 * 1024;
static uint8_t* audioPsramBuffer = nullptr;
static size_t audioBytesReceived = 0;
static uint32_t currentAudioSampleRate = 24000;

// Gestion des boutons et timers
static bool lastBootState = HIGH;
static uint32_t wakeIdCounter = 0;
static uint32_t lastHeartbeatMs = 0;

// ============================================================================
// Indication visuelle d'etat (LED RGB embarquee + GPIO 11 PWM)
// ============================================================================
void setVisualState(SatelliteState state) {
    currentState = state;
    #ifdef RGB_BUILTIN
    switch (state) {
        case SatelliteState::BOOT:
        case SatelliteState::WIFI_CONNECTING:
            neopixelWrite(PIN_ONBOARD_RGB, 32, 16, 0); // Orange : connexion en cours
            break;
        case SatelliteState::WS_CONNECTING:
            neopixelWrite(PIN_ONBOARD_RGB, 32, 32, 0); // Jaune : attente serveur Jarvis
            break;
        case SatelliteState::IDLE:
            neopixelWrite(PIN_ONBOARD_RGB, 0, 0, 12);  // Bleu doux : veille (MY SCENT • NORMAL)
            digitalWrite(PIN_EXT_BTN_LED, LOW);
            break;
        case SatelliteState::CAPTURING:
        case SatelliteState::SENDING:
            neopixelWrite(PIN_ONBOARD_RGB, 0, 48, 0);  // Vert vif : ecoute (MY SCENT • LISTENING)
            digitalWrite(PIN_EXT_BTN_LED, HIGH);
            break;
        case SatelliteState::WAITING_RESPONSE:
            neopixelWrite(PIN_ONBOARD_RGB, 36, 0, 48); // Violet : reflexion (MY SCENT • THINKING)
            break;
        case SatelliteState::PLAYING:
            neopixelWrite(PIN_ONBOARD_RGB, 0, 40, 48); // Cyan : parole (MY SCENT • ANSWERING)
            break;
        case SatelliteState::ERROR:
            neopixelWrite(PIN_ONBOARD_RGB, 64, 0, 0);  // Rouge : erreur (MY SCENT • ERROR)
            break;
    }
    #endif
}

// ============================================================================
// Envoi de messages JSON vers le serveur Jarvis (/satellite)
// ============================================================================
void sendHello() {
    JsonDocument doc;
    doc["type"]      = "hello";
    doc["satellite"] = JARVIS_SATELLITE_ID;
    doc["token"]     = JARVIS_SATELLITE_TOKEN;

    String payload;
    serializeJson(doc, payload);
    wsClient.sendTXT(payload);
    Serial.printf("[WS -> Jarvis] Envoi authentification hello (satellite='%s')\n", JARVIS_SATELLITE_ID);
}

void sendWakeRequest() {
    if (!wsAuthenticated) {
        Serial.println("[Attention] Pas encore authentifie aupres de Jarvis ! Verifie Wi-Fi/Serveur/Token.");
        return;
    }
    wakeIdCounter++;
    JsonDocument doc;
    doc["type"]  = "reveil";
    doc["id"]    = wakeIdCounter;
    doc["score"] = 0.95;

    String payload;
    serializeJson(doc, payload);
    wsClient.sendTXT(payload);
    setVisualState(SatelliteState::CAPTURING);
    Serial.printf("[WS -> Jarvis] Declenchement reveil envoye (id=%lu, score=0.95)\n", (unsigned long)wakeIdCounter);
}

void sendSimulatedUtterance() {
    if (!wsAuthenticated) return;

    Serial.println("[Simulation Audio] Envoi de 0.5 s de PCM 16 kHz (16000 octets) + fin_parole...");
    setVisualState(SatelliteState::SENDING);

    // Envoie 4 blocs de 4000 octets de silence PCM 16-bit LE pour tester le flux binaire
    uint8_t dummyPcm[1000] = {0};
    for (int i = 0; i < 16; i++) {
        wsClient.sendBIN(dummyPcm, sizeof(dummyPcm));
    }

    JsonDocument doc;
    doc["type"] = "fin_parole";
    String payload;
    serializeJson(doc, payload);
    wsClient.sendTXT(payload);
    setVisualState(SatelliteState::WAITING_RESPONSE);
}

// ============================================================================
// Gestionnaire d'evenements WebSocket (/satellite)
// ============================================================================
void onWebSocketEvent(WStype_t type, uint8_t* payload, size_t length) {
    switch (type) {
        case WStype_DISCONNECTED:
            wsAuthenticated = false;
            setVisualState(SatelliteState::WS_CONNECTING);
            Serial.println("[WS] Deconnecte du serveur Jarvis. Reconnexion automatique...");
            break;

        case WStype_CONNECTED:
            Serial.printf("[WS] Connecte a ws://%s:%d%s !\n", JARVIS_WS_HOST, JARVIS_WS_PORT, JARVIS_WS_PATH);
            sendHello();
            break;

        case WStype_TEXT: {
            JsonDocument doc;
            DeserializationError err = deserializeJson(doc, payload, length);
            if (err) {
                Serial.printf("[WS] Erreur JSON: %s\n", err.c_str());
                return;
            }

            const char* msgType = doc["type"] | "";

            if (strcmp(msgType, "pret") == 0) {
                wsAuthenticated = true;
                assignedRoom = doc["piece"] | "non definie";
                setVisualState(SatelliteState::IDLE);
                Serial.println("============================================================");
                Serial.printf("  [Jarvis -> S3] AUTHENTIFIE ! Piece : '%s'\n", assignedRoom.c_str());
                Serial.println("  -> Appuie sur le bouton BOOT (GPIO 0) pour tester un reveil !");
                Serial.println("============================================================");
            }
            else if (strcmp(msgType, "etat") == 0) {
                const char* etat = doc["etat"] | "";
                Serial.printf("[Jarvis Etat] -> %s\n", etat);
                if (strcmp(etat, "veille") == 0)     setVisualState(SatelliteState::IDLE);
                else if (strcmp(etat, "ecoute") == 0) setVisualState(SatelliteState::CAPTURING);
                else if (strcmp(etat, "reflexion") == 0) setVisualState(SatelliteState::WAITING_RESPONSE);
                else if (strcmp(etat, "parole") == 0) setVisualState(SatelliteState::PLAYING);
            }
            else if (strcmp(msgType, "reveil_accepte") == 0) {
                bool accuseVocal = doc["accuse_vocal"] | false;
                Serial.printf("[Jarvis Arbitrage] Reveil ACCEPTE (accuse_vocal=%s)\n",
                              accuseVocal ? "oui" : "non");
                // En mode test sans micro I2S branche, on envoie un court flux + fin_parole
                sendSimulatedUtterance();
            }
            else if (strcmp(msgType, "reveil_refuse") == 0) {
                Serial.println("[Jarvis Arbitrage] Reveil REFUSE (un autre micro a gagne).");
                setVisualState(SatelliteState::IDLE);
            }
            else if (strcmp(msgType, "transcription") == 0) {
                Serial.printf("[Jarvis Entendu] \"%s\"\n", (const char*)(doc["texte"] | ""));
            }
            else if (strcmp(msgType, "progression") == 0) {
                Serial.printf("[Jarvis Progression] \"%s\"\n", (const char*)(doc["texte"] | ""));
            }
            else if (strcmp(msgType, "texte") == 0) {
                Serial.printf("[Jarvis Reponse] \"%s\"\n", (const char*)(doc["texte"] | ""));
            }
            else if (strcmp(msgType, "audio_debut") == 0) {
                currentAudioSampleRate = doc["freq"] | 24000;
                audioBytesReceived = 0;
                setVisualState(SatelliteState::PLAYING);
                Serial.printf("[Jarvis Audio] Debut flux PCM (%lu Hz) -> stockage en PSRAM...\n",
                              (unsigned long)currentAudioSampleRate);
            }
            else if (strcmp(msgType, "audio_fin") == 0) {
                float durationSec = (float)audioBytesReceived / (float)(currentAudioSampleRate * 2);
                Serial.printf("[Jarvis Audio] Fin flux PCM : %lu octets recus en PSRAM (%.2f s @ %lu Hz) [OK]\n",
                              (unsigned long)audioBytesReceived,
                              durationSec,
                              (unsigned long)currentAudioSampleRate);
            }
            else if (strcmp(msgType, "relance") == 0) {
                float sec = doc["secondes"] | 8.0f;
                Serial.printf("[Jarvis Conversation] Fenetre de relance ouverte (%.1f s)\n", sec);
            }
            else if (strcmp(msgType, "veille_forcee") == 0) {
                Serial.println("[Jarvis Conversation] Retour en veille forcee.");
                setVisualState(SatelliteState::IDLE);
            }
            else if (strcmp(msgType, "erreur") == 0) {
                setVisualState(SatelliteState::ERROR);
                Serial.printf("[Jarvis ERREUR] %s\n", (const char*)(doc["message"] | ""));
            }
            break;
        }

        case WStype_BIN: {
            // Reception des trames binaires PCM de Jarvis -> ecriture directe en PSRAM Octal
            if (audioPsramBuffer != nullptr && (audioBytesReceived + length) <= AUDIO_RINGBUF_SIZE) {
                memcpy(audioPsramBuffer + audioBytesReceived, payload, length);
            }
            audioBytesReceived += length;
            break;
        }

        default:
            break;
    }
}

// ============================================================================
// Initialisation (setup) et boucle principale (loop)
// ============================================================================
void setup() {
    Serial.begin(115200);
    delay(1000);

    pinMode(PIN_BOOT_BTN, INPUT_PULLUP);
    pinMode(PIN_EXT_BTN, INPUT_PULLUP);
    pinMode(PIN_EXT_BTN_LED, OUTPUT);
    setVisualState(SatelliteState::BOOT);

    Serial.println();
    Serial.println("============================================================");
    Serial.println("  JARVIS SATELLITE (s3-jarvis-node) — PHASE 4 (WI-FI & WS)");
    Serial.println("============================================================");

    // 1. Allocation du RingBuffer Audio de 512 Ko dans la PSRAM Octal
    audioPsramBuffer = (uint8_t*)heap_caps_malloc(AUDIO_RINGBUF_SIZE, MALLOC_CAP_SPIRAM);
    if (audioPsramBuffer != nullptr) {
        Serial.printf("  [PSRAM] RingBuffer Audio de %lu Ko alloue avec succes !\n",
                      (unsigned long)(AUDIO_RINGBUF_SIZE / 1024));
    } else {
        Serial.println("  [ERREUR] Impossible d'allouer le RingBuffer en PSRAM !");
    }

    // 2. Connexion Wi-Fi
    setVisualState(SatelliteState::WIFI_CONNECTING);
    Serial.printf("  [Wi-Fi] Connexion a '%s' ", WIFI_SSID);
    WiFi.mode(WIFI_STA);
    WiFi.setSleep(false); // Desactive le modem-sleep pour une latence audio minimale
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

    uint32_t startAttempt = millis();
    while (WiFi.status() != WL_CONNECTED && (millis() - startAttempt) < 15000) {
        delay(400);
        Serial.print(".");
    }
    Serial.println();

    if (WiFi.status() == WL_CONNECTED) {
        Serial.printf("  [Wi-Fi] Connecte ! IP: %s | RSSI: %d dBm | MAC: %s\n",
                      WiFi.localIP().toString().c_str(),
                      WiFi.RSSI(),
                      WiFi.macAddress().c_str());
    } else {
        setVisualState(SatelliteState::ERROR);
        Serial.println("  [Wi-Fi] Echec de connexion ! Verifie WIFI_SSID et WIFI_PASSWORD dans include/secrets.h");
    }

    // 3. Initialisation du client WebSocket vers Jarvis (/satellite)
    setVisualState(SatelliteState::WS_CONNECTING);
    wsClient.begin(JARVIS_WS_HOST, JARVIS_WS_PORT, JARVIS_WS_PATH);
    wsClient.onEvent(onWebSocketEvent);
    wsClient.setReconnectInterval(3000);
    wsClient.enableHeartbeat(15000, 3000, 2);
}

void loop() {
    wsClient.loop();

    // Appui sur le bouton BOOT (GPIO 0) -> Declenche un reveil Jarvis !
    bool bootState = digitalRead(PIN_BOOT_BTN);
    if (bootState != lastBootState) {
        delay(25);
        bootState = digitalRead(PIN_BOOT_BTN);
        if (bootState != lastBootState) {
            lastBootState = bootState;
            if (bootState == LOW) {
                Serial.println("\n[Bouton BOOT] Appui detecte -> Envoi d'un reveil a Jarvis !");
                sendWakeRequest();
            }
        }
    }

    // Heartbeat toutes les 10 secondes
    uint32_t now = millis();
    if (now - lastHeartbeatMs >= 10000) {
        lastHeartbeatMs = now;
        Serial.printf("[Statut %lu s] Wi-Fi: %s (%d dBm) | Jarvis WS: %s | PSRAM libre: %lu Ko\n",
                      (unsigned long)(now / 1000),
                      (WiFi.status() == WL_CONNECTED) ? WiFi.localIP().toString().c_str() : "DECONNECTE",
                      WiFi.RSSI(),
                      wsAuthenticated ? ("PRET (" + assignedRoom + ")").c_str() : "EN ATTENTE",
                      (unsigned long)(ESP.getFreePsram() / 1024));
    }
}
