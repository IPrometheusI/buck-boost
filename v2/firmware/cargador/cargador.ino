/*
 * Cargador solar buck-boost v2 · ATmega328P a 8 MHz (oscilador interno), 3,3 V
 * Se programa por el conector ISP (J3) con un Arduino como programador. Ver v2/firmware/README.md.
 *
 *   PB1 (OC1A)  PWM de Q2, 31,25 kHz      ADC0  corriente, 1 V/A
 *   PB2 (OC1B)  PWM de Q6                 ADC1  VOUT / 2
 *   PB0         puente Q7                 ADC2  panel / 4
 *   PD6, PD7    LED rojo y verde          ADC3  NTC de la celda
 *   PD0, PD1    serie, 38400 baudios      AREF  2,500 V (U5)
 */
#include <avr/wdt.h>
#include "control.h"

constexpr uint8_t PIN_BUCK = 9, PIN_BOOST = 10, PIN_PUENTE = 8, PIN_ROJO = 6, PIN_VERDE = 7;

Control ctl;
Medidas med;
volatile uint16_t cicloA = 0, cicloB = 0;   // ciclo de trabajo, 256 cuentas x 256
volatile uint8_t pasos = 0;

// Cada periodo del PWM reparte la fracción del ciclo (sigma-delta): 8 bits rinden como 16.
ISR(TIMER1_OVF_vect) {
  static uint8_t restoA = 0, restoB = 0, n = 0;
  uint16_t a = cicloA + restoA; restoA = a; OCR1A = a >> 8;
  uint16_t b = cicloB + restoB; restoB = b; OCR1B = b >> 8;
  if (++n >= 32) { n = 0; pasos++; }         // 32 periodos = 1,024 ms
}

void aplica() {
  const uint16_t a = ciclo_q2(ctl.u), b = ciclo_q6(ctl.u);
  noInterrupts(); cicloA = a; cicloB = b; interrupts();
  // Con ciclo 0 el temporizador aún daría un pulso de 125 ns: se desconecta la salida.
  if (a < 0x0200) TCCR1A &= ~_BV(COM1A1); else TCCR1A |= _BV(COM1A1);
  if (b < 0x0200) TCCR1A &= ~_BV(COM1B1); else TCCR1A |= _BV(COM1B1);
  digitalWrite(PIN_PUENTE, ctl.puente);
}

uint16_t lee(uint8_t canal) {
  ADMUX = canal;                             // referencia externa en AREF
  ADCSRA |= _BV(ADSC);
  while (ADCSRA & _BV(ADSC)) {}
  return ADC;
}

void mide() {
  const uint16_t i1 = lee(0), vo = lee(1), vp = lee(2), t = lee(3), i2 = lee(0);
  med.i_mA    = (uint32_t)(i1 + i2) * 1250 / 1024;
  med.vout_mV = (uint32_t)vo * 5000 / 1024;
  med.vp_mV   = (uint32_t)vp * 10000 / 1024;
  med.ntc     = t;
}

// Verde: completa. Ámbar: cargando (parpadea si limita el sol). Rojo: destellos = código de falla.
void indica() {
  const uint16_t t = millis() & 2047;
  const uint8_t falla = ctl.estado == FALLA ? ctl.falla : ctl.ausente ? SIN_CELDA : SIN_FALLA;
  bool rojo = false, verde = false;
  if (falla) rojo = (t >> 8) < falla && !(t & 128);
  else switch (ctl.estado) {
    case ESPERA:   rojo = t < 40; break;
    case PRECARGA: rojo = verde = t < 1024; break;
    case CARGA:    rojo = verde = ctl.limite != POR_PANEL || (t & 1023) < 700; break;
    case COMPLETA: verde = true; break;
    default: break;
  }
  digitalWrite(PIN_ROJO, rojo); digitalWrite(PIN_VERDE, verde);
}

// Un campo por paso de control: así el puerto serie nunca detiene el lazo.
void informa(uint16_t paso) {
  static const char NOMBRE[][9] = { "ESPERA", "PRECARGA", "CARGA", "COMPLETA", "FALLA" };
  switch (paso) {
    case 0:   Serial.print(NOMBRE[ctl.estado]); break;
    case 8:   Serial.print(F(" falla=")); Serial.print(ctl.falla); break;
    case 16:  Serial.print(F(" lim="));   Serial.print(ctl.limite); break;
    case 24:  Serial.print(F(" I="));     Serial.print(med.i_mA); break;
    case 32:  Serial.print(F(" Vout="));  Serial.print(med.vout_mV); break;
    case 40:  Serial.print(F(" Vp="));    Serial.print(med.vp_mV); break;
    case 48:  Serial.print(F(" Vref="));  Serial.print(ctl.vp_ref); break;
    case 56:  Serial.print(F(" u="));     Serial.print(ctl.u); break;
    case 64:  Serial.print(F(" ntc="));   Serial.println(med.ntc); break;
  }
}

void setup() {
  pinMode(PIN_BUCK, OUTPUT); pinMode(PIN_BOOST, OUTPUT); pinMode(PIN_PUENTE, OUTPUT);
  pinMode(PIN_ROJO, OUTPUT); pinMode(PIN_VERDE, OUTPUT);
  ADMUX = 0;                                 // AREF externa: nunca seleccionar AVCC ni 1,1 V
  ADCSRA = _BV(ADEN) | _BV(ADPS2) | _BV(ADPS1);   // 125 kHz
  DIDR0 = 0x0F;
  TCCR1A = _BV(WGM10); TCCR1B = _BV(WGM12) | _BV(CS10);   // PWM rápido de 8 bits, 31,25 kHz
  TIMSK1 = _BV(TOIE1);
  Serial.begin(38400);
  wdt_enable(WDTO_120MS);
}

void loop() {
  static uint16_t t_serie = 0;
  if (!pasos) return;
  noInterrupts(); pasos = 0; interrupts();
  wdt_reset();
  mide();
  control_paso(ctl, med);
  aplica();
  indica();
  informa(t_serie);
  if (++t_serie >= S_1) t_serie = 0;
}
