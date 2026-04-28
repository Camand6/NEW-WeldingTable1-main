const int HALL_PIN = A0;

const unsigned long USB_BAUD = 9600;
const unsigned long LINK_BAUD = 9600;
const unsigned long SEND_INTERVAL_MS = 100;

// --------------------------------------------------
// Kalibrering af Hall sensor
// --------------------------------------------------
// Åbn Serial Monitor og se RAW værdier.
// Sæt RAW_MIN til værdien ved pedal i startposition.
// Sæt RAW_MAX til værdien ved pedal helt nede.
const int RAW_MIN = 530;
const int RAW_MAX = 875;

// Hvis pedal virker omvendt, sæt denne til true
const bool INVERT_PEDAL = false;

const int SMOOTH_SAMPLES = 16;
const int PERCENT_HYST = 2;

const int DEADZONE_ENTER_PERCENT = 7;
const int DEADZONE_EXIT_PERCENT = 10;

const int TOPZONE_ENTER_PERCENT = 98;
const int TOPZONE_EXIT_PERCENT = 96;

const bool MIRROR_PROTOCOL_TO_USB = true;

int sampleBuffer[SMOOTH_SAMPLES];
int sampleIndex = 0;
long sampleSum = 0;

int lastSentPercent = -1;
int currentPercent = 0;

bool sendNow = false;
unsigned long lastSendTime = 0;

bool inDeadzone = true;
bool inTopzone = false;

int clampInt(int value, int minValue, int maxValue) {
  if (value < minValue) return minValue;
  if (value > maxValue) return maxValue;
  return value;
}

int mapRawToPercent(int rawValue) {
  int low = min(RAW_MIN, RAW_MAX);
  int high = max(RAW_MIN, RAW_MAX);

  rawValue = clampInt(rawValue, low, high);

  long span = (long)high - (long)low;
  if (span <= 0) {
    return 0;
  }

  long shifted = (long)rawValue - (long)low;
  long percent = (shifted * 100L) / span;

  percent = clampInt((int)percent, 0, 100);

  if (RAW_MIN > RAW_MAX) {
    percent = 100 - percent;
  }

  if (INVERT_PEDAL) {
    percent = 100 - percent;
  }

  return clampInt((int)percent, 0, 100);
}

int applyZoneHysteresis(int percentValue) {
  int result = percentValue;

  if (inDeadzone) {
    if (result >= DEADZONE_EXIT_PERCENT) {
      inDeadzone = false;
    } else {
      result = 0;
    }
  } else {
    if (result <= DEADZONE_ENTER_PERCENT) {
      inDeadzone = true;
      result = 0;
    }
  }

  if (inTopzone) {
    if (result <= TOPZONE_EXIT_PERCENT) {
      inTopzone = false;
    } else {
      result = 100;
    }
  } else {
    if (result >= TOPZONE_ENTER_PERCENT) {
      inTopzone = true;
      result = 100;
    }
  }

  return result;
}

void sendPedalPercent(int percentValue, int rawValue) {
  Serial1.print("I1234,P");
  Serial1.println(percentValue);

  if (MIRROR_PROTOCOL_TO_USB) {
    Serial.print("RAW:");
    Serial.print(rawValue);
    Serial.print(";P:");
    Serial.println(percentValue);
  }
}

int readSmoothedRaw() {
  int newSample = analogRead(HALL_PIN);

  sampleSum -= sampleBuffer[sampleIndex];
  sampleBuffer[sampleIndex] = newSample;
  sampleSum += newSample;

  sampleIndex++;
  if (sampleIndex >= SMOOTH_SAMPLES) {
    sampleIndex = 0;
  }

  return (int)(sampleSum / SMOOTH_SAMPLES);
}

void updatePedalState() {
  int smoothedRaw = readSmoothedRaw();
  int newPercent = applyZoneHysteresis(mapRawToPercent(smoothedRaw));

  if (lastSentPercent < 0) {
    currentPercent = newPercent;
    sendNow = true;
    return;
  }

  if (abs(newPercent - currentPercent) >= PERCENT_HYST) {
    currentPercent = newPercent;
    sendNow = true;
  }
}

void setup() {
  Serial.begin(USB_BAUD);
  Serial1.begin(LINK_BAUD);

  pinMode(HALL_PIN, INPUT);

  int firstValue = analogRead(HALL_PIN);
  sampleSum = 0;

  for (int i = 0; i < SMOOTH_SAMPLES; i++) {
    sampleBuffer[i] = firstValue;
    sampleSum += firstValue;
  }

  int firstPercent = mapRawToPercent(firstValue);

  inDeadzone = firstPercent <= DEADZONE_ENTER_PERCENT;
  inTopzone = firstPercent >= TOPZONE_ENTER_PERCENT;

  currentPercent = applyZoneHysteresis(firstPercent);
  sendNow = true;
}

void loop() {
  updatePedalState();

  unsigned long now = millis();
  bool timeToSend = (now - lastSendTime) >= SEND_INTERVAL_MS;

  if (sendNow || timeToSend) {
    int raw = readSmoothedRaw();
    sendPedalPercent(currentPercent, raw);

    lastSentPercent = currentPercent;
    lastSendTime = now;
    sendNow = false;
  }
}