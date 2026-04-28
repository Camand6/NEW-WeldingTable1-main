bool parseBoolField(const char* line, const char* key, bool fallback) {
  const char* pos = strstr(line, key);
  if (!pos) return fallback;

  pos += strlen(key);
  long value = strtol(pos, nullptr, 10);
  return value != 0;
}

long parseLongField(const char* line, const char* key, long fallback) {
  const char* pos = strstr(line, key);
  if (!pos) return fallback;

  pos += strlen(key);
  return strtol(pos, nullptr, 10);
}

int parseDirectionField(const char* line, const char* key, int fallback) {
  long raw = parseLongField(line, key, fallback);
  return (raw >= 0) ? 1 : -1;
}

void handleDataFromRPi() {
  if (!fullLineFromRpiArrived) {
    return;
  }

  fullLineFromRpiArrived = false;

  // Supported format:
  // SPEED:1200;ACC:300;PWR:1;ESTOP:0;DIR:1

  long newSpeed = parseLongField(dataFromRpiBuffer, "SPEED:", commandedSpeed);
  long newAcc   = parseLongField(dataFromRpiBuffer, "ACC:", stepperAcceleration);
  bool newPwr   = parseBoolField(dataFromRpiBuffer, "PWR:", commandPowerOn);
  bool newEstop = parseBoolField(dataFromRpiBuffer, "ESTOP:", commandEstop);
  int newDir    = parseDirectionField(dataFromRpiBuffer, "DIR:", commandedDirection);

  // Keep power command for future UI/system control
  commandPowerOn = newPwr;
  commandEstop = newEstop;
  commandedDirection = newDir;
  setStepperAcceleration(newAcc);

  // Keep compatibility with old physical setup:
  // only apply SPEED directly if power is on
  if (commandPowerOn) {
    setStepperSpeed(newSpeed);
  }

  lastRpiCommandTime = millis();
  rpiLinkAlive = true;
}

void handleDataFromPedal() {
  if (!fullLineFromPedalArrived) {
    return;
  }

  fullLineFromPedalArrived = false;

  // Supported:
  // I1234,P45
  // P45
  // B1
  char* pField = strchr(dataFromPedalBuffer, 'P');
  if (pField != nullptr) {
    long parsedValue = strtol(pField + 1, nullptr, 10);
    setPedalPosition(parsedValue);
    lastPedalPacketTime = millis();
    pedalLinkAlive = true;
  }

  char* bField = strchr(dataFromPedalBuffer, 'B');
  if (bField != nullptr) {
    long parsedValue = strtol(bField + 1, nullptr, 10);
    setPedalButtonState(parsedValue);
  }
}