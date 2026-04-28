void updateSafetyState() {
  unsigned long now = millis();

  // Active LOW because of INPUT_PULLUP
  estopActive = (digitalRead(estopPin) == LOW);
  cabinetEnabled = (digitalRead(cabinetEnablePin) == LOW);

  if ((now - lastRpiCommandTime) > RPI_COMMAND_TIMEOUT_MS) {
    rpiLinkAlive = false;

    if (USE_RPI_TIMEOUT_STOP) {
      commandedSpeed = 0;
    }
  }

  if ((now - lastPedalPacketTime) > PEDAL_TIMEOUT_MS) {
    pedalLinkAlive = false;

    if (USE_PEDAL_TIMEOUT_ZERO) {
      pedalPosition = 0;
      setStepperSpeed(0);
    }
  }

  // LED behavior
  static unsigned long lastBlink = 0;
  static bool ledState = false;

  bool blinkFault =
      (USE_HARDWIRED_ESTOP && estopActive) ||
      (USE_RPI_TIMEOUT_STOP && !rpiLinkAlive) ||
      (USE_CABINET_ENABLE && !cabinetEnabled);

  if (blinkFault) {
    if (now - lastBlink >= 200) {
      lastBlink = now;
      ledState = !ledState;
      digitalWrite(ledPin1, ledState ? HIGH : LOW);
    }
    return;
  }

  if (motionAllowed() && commandedSpeed > 0) {
    digitalWrite(ledPin1, HIGH);
  } else {
    digitalWrite(ledPin1, LOW);
  }
}

void updateAngleEstimate() {
  static unsigned long lastUpdateTime = millis();

  unsigned long now = millis();
  float dt = (now - lastUpdateTime) / 1000.0f;
  lastUpdateTime = now;

  float signedRpm = 0.0f;

  if (motionAllowed()) {
    float signedSpeed = (float)commandedSpeed * (float)commandedDirection;
    signedRpm = (signedSpeed / STEPS_PER_REV) * 60.0f;
  }

  angleDeg += signedRpm * 6.0f * dt;

  while (angleDeg >= 360.0f) angleDeg -= 360.0f;
  while (angleDeg < 0.0f) angleDeg += 360.0f;
}