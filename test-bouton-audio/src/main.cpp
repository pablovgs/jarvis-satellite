#include <Arduino.h>
#include <driver/i2s.h>
#include <math.h>

// ============================================================================
// TEST MATERIEL ISOLE : Bouton poussoir métallique 16 mm + Anneau LED + Audio
// ============================================================================
// Câblage testé :
//   - Bouton C   <-> GND
//   - Bouton NO  <-> ESP32-S3 GPIO 10 (INPUT_PULLUP)
//   - LED +      <-> ESP32-S3 GPIO 11 (PWM LEDC)
//   - LED -      <-> GND
//   - (Si ampli branché) : GPIO 7 (BCLK), 15 (LRC), 16 (DIN), SD au 3V3
// ============================================================================

static constexpr uint8_t PIN_BTN_CONTACT = 10;
static constexpr uint8_t PIN_BTN_LED     = 11;
static constexpr uint8_t PWM_CHANNEL     = 0;

// Broches I2S pour le haut-parleur (si branché)
static constexpr i2s_port_t I2S_PORT     = I2S_NUM_1;
static constexpr int PIN_I2S_BCLK        = 7;
static constexpr int PIN_I2S_LRC         = 15;
static constexpr int PIN_I2S_DIN         = 16;
static bool i2sAudioAvailable            = false;

static bool lastButtonState = HIGH;
static uint32_t pressCount  = 0;

// Initialisation I2S optionnelle (pour le retour sonore de clic)
void setupI2S() {
    i2s_config_t config = {
        .mode = (i2s_mode_t)(I2S_MODE_MASTER | I2S_MODE_TX),
        .sample_rate = 24000,
        .bits_per_sample = I2S_BITS_PER_SAMPLE_16BIT,
        .channel_format = I2S_CHANNEL_FMT_RIGHT_LEFT,
        .communication_format = I2S_COMM_FORMAT_STAND_I2S,
        .intr_alloc_flags = ESP_INTR_FLAG_LEVEL1,
        .dma_buf_count = 8,
        .dma_buf_len = 256,
        .use_apll = false,
        .tx_desc_auto_clear = true,
        .fixed_mclk = 0
    };

    i2s_pin_config_t pins = {
        .bck_io_num   = PIN_I2S_BCLK,
        .ws_io_num    = PIN_I2S_LRC,
        .data_out_num = PIN_I2S_DIN,
        .data_in_num  = I2S_PIN_NO_CHANGE
    };

    if (i2s_driver_install(I2S_PORT, &config, 0, NULL) == ESP_OK) {
        if (i2s_set_pin(I2S_PORT, &pins) == ESP_OK) {
            i2sAudioAvailable = true;
        }
    }
}

// Bip sonore court de confirmation (880 Hz, 80 ms)
void playClickBeep() {
    if (!i2sAudioAvailable) return;
    const uint32_t sampleRate = 24000;
    const size_t totalSamples = (sampleRate * 80) / 1000;
    const size_t chunkSize = 128;
    int16_t buffer[chunkSize * 2];

    float phase = 0.0f;
    float phaseInc = (2.0f * M_PI * 880.0f) / (float)sampleRate;
    int16_t maxVal = (int16_t)(32767.0f * 0.22f);

    size_t samplesGenerated = 0;
    while (samplesGenerated < totalSamples) {
        size_t toGen = min(chunkSize, totalSamples - samplesGenerated);
        for (size_t i = 0; i < toGen; i++) {
            int16_t sample = (int16_t)(sinf(phase) * maxVal);
            buffer[i * 2]     = sample;
            buffer[i * 2 + 1] = sample;
            phase += phaseInc;
            if (phase >= 2.0f * M_PI) phase -= 2.0f * M_PI;
        }
        size_t written = 0;
        i2s_write(I2S_PORT, buffer, toGen * 2 * sizeof(int16_t), &written, portMAX_DELAY);
        samplesGenerated += toGen;
    }
}

void setup() {
    Serial.begin(115200);
    delay(1000);

    Serial.println();
    Serial.println("============================================================");
    Serial.println("   TEST MATERIEL ISOLE : BOUTON POUSSOIR 16MM & ANNEAU LED");
    Serial.println("============================================================");

    // 1. Configuration de l'entrée bouton (PULLUP interne)
    pinMode(PIN_BTN_CONTACT, INPUT_PULLUP);
    Serial.println(" [OK] Broche GPIO 10 configuree en INPUT_PULLUP (Contact NO)");

    // 2. Configuration du PWM pour la LED du bouton (5 kHz, 8 bits de résolution)
    ledcSetup(PWM_CHANNEL, 5000, 8);
    ledcAttachPin(PIN_BTN_LED, PWM_CHANNEL);
    ledcWrite(PWM_CHANNEL, 0);
    Serial.println(" [OK] Broche GPIO 11 configuree en PWM LEDC (Anneau LED rouge)");

    // 3. Audio optionnel si l'ampli est toujours câblé
    setupI2S();
    if (i2sAudioAvailable) {
        Serial.println(" [OK] Retour audio I2S active (Bip sur appui)");
    }

    // Animation de bienvenue sur la LED rouge du bouton (fondu aller-retour)
    Serial.println(" -> Test de l'anneau LED (Fondu d'allumage)...");
    for (int duty = 0; duty <= 255; duty += 5) {
        ledcWrite(PWM_CHANNEL, duty);
        delay(10);
    }
    for (int duty = 255; duty >= 30; duty -= 5) {
        ledcWrite(PWM_CHANNEL, duty);
        delay(10);
    }
    Serial.println(" -> Anneau LED passe en mode 'respiration' (veille douce).");
    Serial.println("============================================================\n");
}

void loop() {
    // 1. Lecture de l'état du bouton avec anti-rebond matériel/logiciel
    bool currentState = digitalRead(PIN_BTN_CONTACT);
    if (currentState != lastButtonState) {
        delay(20); // Anti-rebond 20 ms
        currentState = digitalRead(PIN_BTN_CONTACT);
        if (currentState != lastButtonState) {
            lastButtonState = currentState;

            if (currentState == LOW) {
                // Bouton enfoncé !
                pressCount++;
                Serial.printf("[BOUTON] >> APPUYE ! (Compteur: %lu) <<\n", pressCount);
                
                // LED bouton à 100% et LED RGB en rouge
                ledcWrite(PWM_CHANNEL, 255);
                #ifdef RGB_BUILTIN
                neopixelWrite(RGB_BUILTIN, 64, 0, 0);
                #endif

                // Bip sonore
                playClickBeep();
            } else {
                // Bouton relâché !
                Serial.println("[BOUTON] .. Relache ..");
                #ifdef RGB_BUILTIN
                neopixelWrite(RGB_BUILTIN, 0, 30, 0); // Vert doux
                #endif
            }
        }
    }

    // 2. Si le bouton est relâché, effet "respiration" douce sur l'anneau LED
    if (lastButtonState == HIGH) {
        float angle = (millis() % 3000) / 3000.0f * 2.0f * M_PI;
        // Varie doucement entre ~15 (lueur subtile) et ~120 (bonne visibilité)
        uint8_t breathDuty = (uint8_t)(40 + 35 * sinf(angle));
        ledcWrite(PWM_CHANNEL, breathDuty);
    }

    delay(10);
}
