int serialPedalSpeed = 9600;

void setupSerialPedal() {
  Serial1.setTX(0);
  Serial1.setRX(1);
  Serial1.begin(serialPedalSpeed);
}

void readSerialFromPedal() {
  static int index = 0;

  while (Serial1.available() > 0) {
    char c = Serial1.read();

    if (c == '\r') {
      continue;
    }

    if (c == '\n') {
      dataFromPedalBuffer[index] = '\0';
      fullLineFromPedalArrived = true;
      index = 0;
      return;
    }

    if (index < (int)sizeof(dataFromPedalBuffer) - 1) {
      dataFromPedalBuffer[index++] = c;
    } else {
      // buffer overflow protection
      index = 0;
    }
  }
}

void writeSerialToPedal() {
  // Reserved for future use.
}