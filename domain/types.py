import math
from dataclasses import dataclass
from enum import Enum


class Focus(str, Enum):
    RPM = "RPM"
    DIAM = "DIAM"
    TS = "TS"


class MasterMode(str, Enum):
    RPM = "RPM"
    TS = "TS"


class MachineState(str, Enum):
    OFF = "OFF"
    LOCKED = "LOCKED"
    READY = "READY"
    RUN = "RUN"
    ESTOP = "ESTOP"
    FAULT = "FAULT"


class FaultCode(str, Enum):
    NONE = "NONE"
    TRANSPORT_LOST = "TRANSPORT_LOST"
    INPUT_TIMEOUT = "INPUT_TIMEOUT"


class FeedbackLevel(str, Enum):
    NONE = "NONE"
    INFO = "INFO"
    WARNING = "WARNING"
    ALARM = "ALARM"


@dataclass(frozen=True)
class Config:
    dt: float = 0.02
    ramp_rpm_per_s: float = 25.0

    rpm_min: float = 0.0
    rpm_max: float = 20.0

    d_min: float = 5.0
    d_max: float = 140.0

    direction_change_rpm_thresh: float = 5.0
    double_heel_window_s: float = 0.40

    pedal_zero_threshold_percent: float = 2.0

    input_timeout_s: float = 0.75
    feedback_hold_s: float = 0.35
    action_feedback_ttl_s: float = 1.60

    stepper_scale: float = 400.0
    default_stepper_acc: float = 200.0


@dataclass(frozen=True)
class HardwareInput:
    pedal_percent: int | None = None
    rpm_actual: float | None = None
    angle_deg: float | None = None


@dataclass(frozen=True)
class HardwareCommand:
    stepper_speed: float
    stepper_acc: float
    power_on: bool
    estop: bool
    direction: int


def clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


def calc_ts_from_rpm(diameter_mm: float, rpm: float) -> float:
    return (math.pi * diameter_mm) * rpm


def calc_rpm_from_ts(diameter_mm: float, ts_mm_min: float) -> float:
    if diameter_mm <= 0:
        return 0.0
    return ts_mm_min / (math.pi * diameter_mm)