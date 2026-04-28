void setupPins() {
  // Stepper outputs
  pinMode(stepStepPin, OUTPUT);
  pinMode(stepDirPin, OUTPUT);
  pinMode(stepEnablePin, OUTPUT);

  // Driver disabled at boot
  digitalWrite(stepEnablePin, HIGH);

  // Reserved safety inputs
  pinMode(estopPin, INPUT_PULLUP);
  pinMode(cabinetEnablePin, INPUT_PULLUP);

  // LED
  pinMode(ledPin1, OUTPUT);
  digitalWrite(ledPin1, LOW);
}