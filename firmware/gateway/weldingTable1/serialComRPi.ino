int serialRPiSpeed = 115200;

void setupSerialRpi() {
  Serial.begin(serialRPiSpeed);
}

void readSerialFromRPi() {
  static int index = 0;

  while (Serial.available() > 0) {
    char c = Serial.read();

    if (c == '\r') {
      continue;
    }

    if (c == '\n') {
      dataFromRpiBuffer[index] = '\0';
      fullLineFromRpiArrived = true;
      index = 0;
      return;
    }

    if (index < (int)sizeof(dataFromRpiBuffer) - 1) {
      dataFromRpiBuffer[index++] = c;
    } else {
      // buffer overflow protection
      index = 0;
    }
  }
}

void writeSerialToRPi() {
  if (!fullLineToRpiReady) {
    return;
  }

  Serial.print(dataToRpiBuffer);
  fullLineToRpiReady = false;
}