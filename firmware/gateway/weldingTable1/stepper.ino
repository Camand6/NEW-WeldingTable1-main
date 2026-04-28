long clampLongValue(long value, long minValue, long maxValue) {
  if (value < minValue) return minValue;
  if (value > maxValue) return maxValue;
  return value;
}

void setupStepper() {
  tableStepper.setMaxSpeed((float)STEPPER_SPEED_MAX);
  tableStepper.setAcceleration((float)stepperAcceleration);
  tableStepper.setCurrentPosition(0);

  setDriverEnabled(true);
  tableStepper.setSpeed(0.0f);
}

void setDriverEnabled(bool enabled) {
  // Typical driver logic:
  // LOW  = enabled
  // HIGH = disabled
  digitalWrite(stepEnablePin, enabled ? LOW : HIGH);
}

void setStepperSpeed(long value) {
  commandedSpeed = clampLongValue(value, STEPPER_SPEED_MIN, STEPPER_SPEED_MAX);
}

void setStepperAcceleration(long value) {
  stepperAcceleration = clampLongValue(value, STEPPER_ACC_MIN, STEPPER_ACC_MAX);
  tableStepper.setAcceleration((float)stepperAcceleration);
}

void setStepperMaxSpeed(long value) {
  stepperMaxSpeed = clampLongValue(value, STEPPER_SPEED_MIN, STEPPER_SPEED_MAX);
}

bool motionAllowed() {
  if (commandEstop) return false;
  if (USE_HARDWIRED_ESTOP && estopActive) return false;
  if (USE_CABINET_ENABLE && !cabinetEnabled) return false;
  if (USE_RPI_TIMEOUT_STOP && !rpiLinkAlive) return false;
  return true;
}

void handleStepper() {
  if (!motionAllowed()) {
    tableStepper.setSpeed(0.0f);
    setDriverEnabled(false);
    rpmEstimate = 0.0f;
    return;
  }

  setDriverEnabled(true);

  float signedSpeed = (float)commandedSpeed * (float)commandedDirection;
  tableStepper.setSpeed(signedSpeed);
  tableStepper.runSpeed();

  rpmEstimate = (abs(signedSpeed) / STEPS_PER_REV) * 60.0f;
}