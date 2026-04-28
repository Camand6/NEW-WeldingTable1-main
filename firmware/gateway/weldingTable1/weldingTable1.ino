#include <AccelStepper.h>

#define motorInterfaceType 1

// --------------------------------------------------
// Pin layout
// --------------------------------------------------
// GP0 : Serial1 TX -> HC-12 RX
// GP1 : Serial1 RX -> HC-12 TX
const int stepStepPin   = 3;   // GP3
const int stepDirPin    = 4;   // GP4
const int stepEnablePin = 5;   // GP5

// Reserved for future safety hardware
const int estopPin         = 8;   // GP8
const int cabinetEnablePin = 9;   // GP9

const int ledPin1 = 25;           // onboard LED

// --------------------------------------------------
// Future safety flags
// Keep FALSE for now so system runs without wiring.
// --------------------------------------------------
const bool USE_HARDWIRED_ESTOP   = false;
const bool USE_CABINET_ENABLE    = false;
const bool USE_RPI_TIMEOUT_STOP  = false;
const bool USE_PEDAL_TIMEOUT_ZERO = false;

// --------------------------------------------------
// Stepper / mechanics
// --------------------------------------------------
AccelStepper tableStepper(motorInterfaceType, stepStepPin, stepDirPin);

const long STEPPER_SPEED_MIN = 0;
const long STEPPER_SPEED_MAX = 5000;     // steps/second
const long STEPPER_ACC_MIN   = 1;
const long STEPPER_ACC_MAX   = 20000;
const float STEPS_PER_REV    = 400.0f;   // adjust later if needed

// --------------------------------------------------
// Communication timing
// --------------------------------------------------
const unsigned long RPI_COMMAND_TIMEOUT_MS = 700;
const unsigned long PEDAL_TIMEOUT_MS = 500;

// --------------------------------------------------
// State from RPi
// --------------------------------------------------
long commandedSpeed = 0;         // steps/second
long stepperMaxSpeed = 800;      // used for pedal direct control
long stepperAcceleration = 200;  // steps/s^2
int commandedDirection = 1;      // 1 or -1
bool commandPowerOn = false;
bool commandEstop = false;

// --------------------------------------------------
// Local input state
// --------------------------------------------------
long pedalPosition = 0;          // 0..100
long pedalButton = 0;
long buttonPosition = 0;         // reserved for future

bool estopActive = false;
bool cabinetEnabled = true;      // default true while feature disabled
bool rpiLinkAlive = false;
bool pedalLinkAlive = false;

// --------------------------------------------------
// Derived status
// --------------------------------------------------
float rpmEstimate = 0.0f;
float angleDeg = 0.0f;

// --------------------------------------------------
// Timing
// --------------------------------------------------
unsigned long lastRpiCommandTime = 0;
unsigned long lastPedalPacketTime = 0;

// --------------------------------------------------
// Buffers
// --------------------------------------------------
char dataFromRpiBuffer[128];
char dataToRpiBuffer[160];
char dataFromPedalBuffer[128];

bool fullLineFromRpiArrived = false;
bool fullLineFromPedalArrived = false;
bool fullLineToRpiReady = false;

// --------------------------------------------------
// Function declarations
// --------------------------------------------------
void setupSerialRpi();
void readSerialFromRPi();
void writeSerialToRPi();

void setupSerialPedal();
void readSerialFromPedal();
void writeSerialToPedal();

void setupPins();
void setupInterrupts();

void setupStepper();
void handleStepper();
void setStepperSpeed(long value);
void setStepperAcceleration(long value);
void setStepperMaxSpeed(long value);
void setDriverEnabled(bool enabled);
bool motionAllowed();

void handleDataFromRPi();
void handleDataFromPedal();

void messageToRpiTime();
void messageToRpi();

void updateSafetyState();
void updateAngleEstimate();
const char* currentStatusText();

void setup() {
  setupSerialRpi();
  setupSerialPedal();
  setupPins();
  setupInterrupts();
  setupStepper();

  lastRpiCommandTime = millis();
  lastPedalPacketTime = millis();

  Serial.println("BOOT:GATEWAY1");
}

void loop() {
  readSerialFromRPi();
  readSerialFromPedal();

  handleDataFromRPi();
  handleDataFromPedal();

  updateSafetyState();
  handleStepper();
  updateAngleEstimate();

  messageToRpiTime();

  writeSerialToRPi();
  writeSerialToPedal();
}