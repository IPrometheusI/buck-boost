/*
 * Controlador CC-CV — Cargador Solar Buck-Boost No Inversor
 *
 * Hardware: ESP32-DevKit V1, ADS1115 (I2C @ 0x48),
 *           2x IRLZ44N (Q1,Q2), AO3401A (Q3), 2x SS34,
 *           L=1mH, C=470uF, Rshunt=10mOhm, LED bicolor
 *
 * Pines:  GPIO25 PWM (Q1+Q2), GPIO26 desacople (Q3),
 *         GPIO32 LED rojo,    GPIO33 LED verde,
 *         GPIO21 SDA,         GPIO22 SCL
 *
 * Compatible con ESP32 Arduino Core 2.x y 3.x
 */

#include <Wire.h>
#include <Adafruit_ADS1X15.h>

// ─── Pines ESP32 ─────────────────────────────────────────
constexpr uint8_t PIN_PWM       = 25;
constexpr uint8_t PIN_DECOUPLE  = 26;
constexpr uint8_t PIN_LED_RED   = 32;
constexpr uint8_t PIN_LED_GREEN = 33;
constexpr uint8_t PIN_SDA       = 21;
constexpr uint8_t PIN_SCL       = 22;

// ─── PWM (LEDC) ─────────────────────────────────────────
constexpr uint8_t  LEDC_CH   = 0;
constexpr uint32_t PWM_FREQ  = 30000;
constexpr uint8_t  PWM_BITS  = 11;
constexpr uint32_t PWM_MAX   = (1u << PWM_BITS) - 1;  // 2047

// ─── Parametros del controlador ──────────────────────────
constexpr float R_SHUNT  = 0.01f;    // 10 mOhm
constexpr float I_TARGET = 1.20f;    // consigna efectiva (A)
constexpr float I_ALPHA  = 0.95f;    // factor banda muerta inferior
constexpr float I_TERM   = 0.30f;    // corriente terminacion CV (A)
constexpr float V_MAX    = 4.20f;    // voltaje maximo bateria (V)
constexpr float V_IN_MIN = 2.00f;    // voltaje minimo panel (V)
constexpr float D_MAX    = 0.80f;
constexpr float D_MIN    = 0.05f;
constexpr float D_STEP   = 0.0005f;

// ─── Umbrales LED (voltaje de salida) ────────────────────
constexpr float V_BAT_LOW  = 3.20f;  // bajo este: rojo
constexpr float V_BAT_HIGH = 4.00f;  // sobre este: verde

// ─── Periodo de control ──────────────────────────────────
// 3 lecturas ADS1115 @ 860 SPS ~ 3.5 ms; 5 ms da margen
constexpr unsigned long CTRL_MS  = 5;
constexpr unsigned long PRINT_MS = 1000;

// ─── Estado ──────────────────────────────────────────────
enum State : uint8_t { STANDBY, CC, CV, DONE };
const char* STATE_STR[] = { "STANDBY", "CC", "CV", "DONE" };

Adafruit_ADS1115 ads;
float D             = D_MIN;
State state         = STANDBY;
unsigned long tCtrl = 0;
unsigned long tLog  = 0;

// ─── Helpers ─────────────────────────────────────────────

void pwmSetup() {
#if defined(ESP_ARDUINO_VERSION_MAJOR) && ESP_ARDUINO_VERSION_MAJOR >= 3
  ledcAttach(PIN_PWM, PWM_FREQ, PWM_BITS);
#else
  ledcSetup(LEDC_CH, PWM_FREQ, PWM_BITS);
  ledcAttachPin(PIN_PWM, LEDC_CH);
#endif
}

void pwmWrite(float duty) {
  uint32_t counts = (uint32_t)(duty * PWM_MAX);
#if defined(ESP_ARDUINO_VERSION_MAJOR) && ESP_ARDUINO_VERSION_MAJOR >= 3
  ledcWrite(PIN_PWM, counts);
#else
  ledcWrite(LEDC_CH, counts);
#endif
}

void batteryConnect()    { digitalWrite(PIN_DECOUPLE, LOW);  }  // Q3 ON
void batteryDisconnect() { digitalWrite(PIN_DECOUPLE, HIGH); }  // Q3 OFF

void setLED(bool red, bool green) {
  digitalWrite(PIN_LED_RED,   red   ? HIGH : LOW);
  digitalWrite(PIN_LED_GREEN, green ? HIGH : LOW);
}

// ─── Setup ───────────────────────────────────────────────

void setup() {
  Serial.begin(115200);

  pinMode(PIN_DECOUPLE, OUTPUT);
  pinMode(PIN_LED_RED,  OUTPUT);
  pinMode(PIN_LED_GREEN, OUTPUT);

  batteryDisconnect();
  setLED(false, false);

  Wire.begin(PIN_SDA, PIN_SCL);

  if (!ads.begin()) {
    Serial.println("ERROR: ADS1115 no encontrado en 0x48");
    while (true) {
      setLED(!digitalRead(PIN_LED_RED), false);
      delay(200);
    }
  }
  ads.setDataRate(RATE_ADS1115_860SPS);
  Serial.println("ADS1115 OK (860 SPS)");

  pwmSetup();
  pwmWrite(D);

  Serial.println("Controlador CC-CV iniciado");
}

// ─── Loop ────────────────────────────────────────────────

void loop() {
  unsigned long now = millis();
  if (now - tCtrl < CTRL_MS) return;
  tCtrl = now;

  // ── 1. Leer sensores ──────────────────────────────────

  // V_in (panel): canal A3, PGA ±4.096 V, x2 por divisor
  ads.setGain(GAIN_ONE);
  float V_in = ads.computeVolts(ads.readADC_SingleEnded(3)) * 2.0f;

  // V_out (bateria): canal A2, PGA ±4.096 V, x2 por divisor
  float V_out = ads.computeVolts(ads.readADC_SingleEnded(2)) * 2.0f;

  // I_charge (shunt): diferencial A0-A1, PGA ±0.256 V
  ads.setGain(GAIN_SIXTEEN);
  float V_shunt  = ads.computeVolts(ads.readADC_Differential_0_1());
  float I_charge = max(0.0f, V_shunt / R_SHUNT);

  // ── 2. Logica de control CC-CV ────────────────────────

  if (V_in < V_IN_MIN) {
    // Proteccion: panel insuficiente
    D = D_MIN;
    state = STANDBY;
    batteryDisconnect();

  } else {
    batteryConnect();

    if (state == DONE) {
      // Carga completa: mantener D minimo
      D = D_MIN;
      // Re-iniciar carga solo si V_out cae significativamente
      if (V_out < V_BAT_HIGH) {
        state = CC;
      }
    } else if (V_out >= V_MAX) {
      // Modo CV: reducir D con incremento doble
      D -= 2.0f * D_STEP;
      if (I_charge > 0.0f && I_charge < I_TERM) {
        state = DONE;
        D = D_MIN;
      } else {
        state = CV;
      }
    } else {
      // Modo CC: regular corriente dentro de banda muerta
      state = CC;
      if (I_charge > I_TARGET) {
        D -= D_STEP;
      } else if (I_charge < I_ALPHA * I_TARGET) {
        D += D_STEP;
      }
    }
  }

  // ── 3. Saturacion y aplicar PWM ───────────────────────

  D = constrain(D, D_MIN, D_MAX);
  pwmWrite(D);

  // ── 4. Indicador LED ──────────────────────────────────

  switch (state) {
    case STANDBY:
      setLED(true, false);              // rojo
      break;
    case CC:
    case CV:
      if (V_out < V_BAT_LOW)
        setLED(true, false);            // rojo: bateria baja
      else if (V_out < V_BAT_HIGH)
        setLED(true, true);             // amarillo: cargando
      else
        setLED(false, true);            // verde: casi llena
      break;
    case DONE:
      setLED(false, true);              // verde: carga completa
      break;
  }

  // ── 5. Telemetria serial (1 Hz) ───────────────────────

  if (now - tLog >= PRINT_MS) {
    tLog = now;
    Serial.printf("[%7s] Vin=%.2f  Vout=%.2f  I=%.3f  D=%.4f\n",
                  STATE_STR[state], V_in, V_out, I_charge, D);
  }
}
