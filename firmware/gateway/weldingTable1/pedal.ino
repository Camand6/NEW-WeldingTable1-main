long clampPedalPercent(long value) {
  if (value < 0) return 0;
  if (value > 100) return 100;
  return value;
}

void setPedalPosition(long value) {
  pedalPosition = clampPedalPercent(value);

  // small deadzone cleanup
  if (pedalPosition <= 4) {
    pedalPosition = 0;
  }

  // Pico styrer selv stepper-speed direkte ud fra pedal
  // for at undgå unødvendig latency.
  // RPi sender stepperMaxSpeed som setpunkt via SPEED.
  long newStepperSpeed = (pedalPosition * stepperMaxSpeed + 50) / 100;
  setStepperSpeed(newStepperSpeed);
}

void setPedalButtonState(long value) {
  pedalButton = (value != 0) ? 1 : 0;
}