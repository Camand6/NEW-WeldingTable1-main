unsigned long lastTimeMessageToRpi = 0;
unsigned long messageToRpiDelay = 100;

void messageToRpiTime() {
  if (millis() - lastTimeMessageToRpi >= messageToRpiDelay) {
    if (!fullLineToRpiReady) {
      messageToRpi();
      lastTimeMessageToRpi = millis();
    }
  }
}

const char* currentStatusText() {
  if (USE_HARDWIRED_ESTOP && estopActive) return "ESTOP_HW";
  if (commandEstop) return "ESTOP_CMD";
  if (USE_CABINET_ENABLE && !cabinetEnabled) return "CABINET_OFF";
  if (USE_RPI_TIMEOUT_STOP && !rpiLinkAlive) return "RPI_TIMEOUT";
  if (USE_PEDAL_TIMEOUT_ZERO && !pedalLinkAlive) return "PEDAL_TIMEOUT";
  if (commandedSpeed > 0) return "RUN";
  return "READY";
}

void messageToRpi() {
  if (fullLineToRpiReady) {
    return;
  }

  snprintf(
    dataToRpiBuffer,
    sizeof(dataToRpiBuffer),
    "ID:TABLE1;STATUS:%s;PEDPOS:%ld;RPM:%.2f;ANGLE:%.1f;ESTOP:%d;CAB:%d;RPI:%d;PEDLINK:%d\n",
    currentStatusText(),
    pedalPosition,
    rpmEstimate,
    angleDeg,
    estopActive ? 1 : 0,
    cabinetEnabled ? 1 : 0,
    rpiLinkAlive ? 1 : 0,
    pedalLinkAlive ? 1 : 0
  );

  fullLineToRpiReady = true;
}