/*
  Turbidity counter using a digital LM393 IR comparator module.

  Principle:
  - The module outputs a digital pulse stream (HIGH/LOW) depending on received IR.
  - We count edges over a fixed time window to approximate intensity/scattering changes.

  Output (CSV, one line per window):
    TURB,<ms>,<count>,<window_ms>,<rate_hz>
*/

// ---- User settings ----
const uint8_t SENSOR_PIN = 2;          // D2 supports external interrupt on Uno
const unsigned long WINDOW_MS = 1000;  // measurement window

// If your module is active-low (very common), set to FALLING.
// If active-high, set to RISING.
const int EDGE_MODE = FALLING;

// Outputs (you said: 2 LEDs + 2 buzzers)
const uint8_t LED_CLEAR_PIN = 3;   // LED 1
const uint8_t LED_DIRTY_PIN = 4;   // LED 2
const uint8_t BUZZER_MOD_PIN = 5;  // Buzzer 1 (passive -> tone())
const uint8_t BUZZER_BAD_PIN = 6;  // Buzzer 2 (passive -> tone())

// Thresholds (Hz) for local alerting (match backend defaults unless you change them there)
const float TH_CLEAR_MAX_HZ = 5.0f;
const float TH_MODERATE_MAX_HZ = 20.0f;

// Buzzer patterns
const unsigned int MOD_FREQ_HZ = 1800;
const unsigned int BAD_FREQ_HZ = 2400;

const unsigned long MOD_BEEP_ON_MS = 200;
const unsigned long MOD_BEEP_OFF_MS = 1800;

const unsigned long BAD_BEEP_ON_MS = 200;
const unsigned long BAD_BEEP_OFF_MS = 300;

// ---- Internal ----
volatile unsigned long edgeCount = 0;

enum Quality { QUALITY_CLEAR = 0, QUALITY_MODERATE = 1, QUALITY_DIRTY = 2 };

struct Beeper {
  uint8_t pin;
  unsigned int freqHz;
  unsigned long onMs;
  unsigned long offMs;
  bool enabled;
  bool isOn;
  unsigned long lastToggleMs;
};

// Explicit prototypes (avoids Arduino IDE auto-prototype issues with custom types)
void onEdge();
Quality classifyQuality(float rateHz);
void setBeeperEnabled(Beeper &b, bool en);
void tickBeeper(Beeper &b, unsigned long nowMs);
void applyOutputs(Quality q);

Quality classifyQuality(float rateHz) {
  if (rateHz <= TH_CLEAR_MAX_HZ) return QUALITY_CLEAR;
  if (rateHz <= TH_MODERATE_MAX_HZ) return QUALITY_MODERATE;
  return QUALITY_DIRTY;
}

static Beeper modBeeper;
static Beeper badBeeper;

void onEdge() {
  edgeCount++;
}

void setBeeperEnabled(Beeper &b, bool en) {
  if (b.enabled == en) return;
  b.enabled = en;
  b.isOn = false;
  b.lastToggleMs = millis();
  noTone(b.pin);
}

void tickBeeper(Beeper &b, unsigned long nowMs) {
  if (!b.enabled) {
    noTone(b.pin);
    return;
  }

  const unsigned long interval = b.isOn ? b.onMs : b.offMs;
  if (nowMs - b.lastToggleMs < interval) return;

  b.lastToggleMs = nowMs;
  b.isOn = !b.isOn;
  if (b.isOn) {
    tone(b.pin, b.freqHz);
  } else {
    noTone(b.pin);
  }
}

void applyOutputs(Quality q) {
  // LEDs:
  // - Clear: LED_CLEAR ON, LED_DIRTY OFF
  // - Moderate: both ON (since you have only 2 LEDs)
  // - Dirty: LED_CLEAR OFF, LED_DIRTY ON
  if (q == QUALITY_CLEAR) {
    digitalWrite(LED_CLEAR_PIN, HIGH);
    digitalWrite(LED_DIRTY_PIN, LOW);
  } else if (q == QUALITY_MODERATE) {
    digitalWrite(LED_CLEAR_PIN, HIGH);
    digitalWrite(LED_DIRTY_PIN, HIGH);
  } else {
    digitalWrite(LED_CLEAR_PIN, LOW);
    digitalWrite(LED_DIRTY_PIN, HIGH);
  }

  // Buzzers:
  // - Moderate: buzzer on pin 5 slow beep
  // - Dirty: buzzer on pin 6 fast beep
  setBeeperEnabled(modBeeper, q == QUALITY_MODERATE);
  setBeeperEnabled(badBeeper, q == QUALITY_DIRTY);
}

void setup() {
  Serial.begin(115200);
  pinMode(SENSOR_PIN, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(SENSOR_PIN), onEdge, EDGE_MODE);

  pinMode(LED_CLEAR_PIN, OUTPUT);
  pinMode(LED_DIRTY_PIN, OUTPUT);
  pinMode(BUZZER_MOD_PIN, OUTPUT);
  pinMode(BUZZER_BAD_PIN, OUTPUT);

  modBeeper.pin = BUZZER_MOD_PIN;
  modBeeper.freqHz = MOD_FREQ_HZ;
  modBeeper.onMs = MOD_BEEP_ON_MS;
  modBeeper.offMs = MOD_BEEP_OFF_MS;
  modBeeper.enabled = false;
  modBeeper.isOn = false;
  modBeeper.lastToggleMs = 0;

  badBeeper.pin = BUZZER_BAD_PIN;
  badBeeper.freqHz = BAD_FREQ_HZ;
  badBeeper.onMs = BAD_BEEP_ON_MS;
  badBeeper.offMs = BAD_BEEP_OFF_MS;
  badBeeper.enabled = false;
  badBeeper.isOn = false;
  badBeeper.lastToggleMs = 0;

  digitalWrite(LED_CLEAR_PIN, LOW);
  digitalWrite(LED_DIRTY_PIN, LOW);
  noTone(BUZZER_MOD_PIN);
  noTone(BUZZER_BAD_PIN);

  Serial.println("TURB,ms,count,window_ms,rate_hz");
}

void loop() {
  const unsigned long startMs = millis();

  noInterrupts();
  edgeCount = 0;
  interrupts();

  while (millis() - startMs < WINDOW_MS) {
    // keep loop responsive; counting happens in ISR
    const unsigned long nowMs = millis();
    tickBeeper(modBeeper, nowMs);
    tickBeeper(badBeeper, nowMs);
    delay(1);
  }

  noInterrupts();
  const unsigned long count = edgeCount;
  interrupts();

  const float rateHz = (count * 1000.0f) / (float)WINDOW_MS;
  const Quality q = classifyQuality(rateHz);
  applyOutputs(q);

  // tick once more after changing state
  const unsigned long afterMs = millis();
  tickBeeper(modBeeper, afterMs);
  tickBeeper(badBeeper, afterMs);

  Serial.print("TURB,");
  Serial.print(millis());
  Serial.print(",");
  Serial.print(count);
  Serial.print(",");
  Serial.print(WINDOW_MS);
  Serial.print(",");
  Serial.println(rateHz, 3);
}
