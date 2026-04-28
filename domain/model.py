from dataclasses import dataclass

from domain.types import (
    Config,
    FaultCode,
    FeedbackLevel,
    Focus,
    HardwareCommand,
    HardwareInput,
    MachineState,
    MasterMode,
    calc_rpm_from_ts,
    calc_ts_from_rpm,
    clamp,
)


@dataclass(frozen=True)
class BannerMessage:
    level: FeedbackLevel
    text: str


class WeldTable:
    """
    Domain model / source of truth.

    Ansvar:
    - Eje domænestate
    - Eje state transitions
    - Eje beregninger og failsafe-logik
    - Eje output-kommando til hardwarelaget

    Ikke ansvar:
    - Serial transport
    - UI widgets
    - Tråd-håndtering
    """

    def __init__(self):
        self.cfg = Config()
        self._now = 0.0

        # -----------------------------
        # Core machine state
        # -----------------------------
        self.state = MachineState.OFF
        self.fault_code = FaultCode.NONE
        self.power_on = False
        self.estop_latched = False

        # -----------------------------
        # Mode / selection state
        # -----------------------------
        self.focus = Focus.RPM
        self.display2_mode = Focus.DIAM
        self.master = MasterMode.RPM

        # -----------------------------
        # User-set values
        # -----------------------------
        self.rpm_set = 10.0
        self.diam_mm = 50.0
        self.ts_mm_min = 0.0
        self.direction = 1

        # -----------------------------
        # Inputs / latches
        # -----------------------------
        self.pedal = 0.0
        self.heel_latch = False

        # -----------------------------
        # Runtime / command values
        # -----------------------------
        self.rpm_command = 0.0
        self.angle_sim_deg = 0.0
        self.stepper_speed = 0.0
        self.stepper_acc = self.cfg.default_stepper_acc

        # -----------------------------
        # External feedback values
        # -----------------------------
        self.rpm_feedback: float | None = None
        self.rpm_feedback_at: float | None = None
        self.angle_feedback_deg: float | None = None
        self.angle_feedback_at: float | None = None
        self.last_input_at: float | None = None

        # -----------------------------
        # Pedal start interlock
        # -----------------------------
        self.hardware_pedal_enabled = False
        self.start_interlock_check_pending = False
        self.pedal_start_interlock_active = False

        # -----------------------------
        # Heel gesture timing
        # -----------------------------
        self._heel_pending = False
        self._heel_pending_t0 = 0.0

        # -----------------------------
        # Transport state
        # -----------------------------
        self.transport_connected = False
        self.transport_name = ""
        self.transport_info_text = ""

        # -----------------------------
        # User feedback state
        # -----------------------------
        self.action_feedback_text = ""
        self.action_feedback_until = 0.0

    # ---------------------------------------------------------
    # Setup / config
    # ---------------------------------------------------------
    def set_hardware_pedal_mode(self, enabled: bool):
        self.hardware_pedal_enabled = enabled

    # ---------------------------------------------------------
    # Simple helpers
    # ---------------------------------------------------------
    def clamp_rpm(self, value: float) -> float:
        return clamp(value, self.cfg.rpm_min, self.cfg.rpm_max)

    def clamp_d(self, value: float) -> float:
        return clamp(value, self.cfg.d_min, self.cfg.d_max)

    def calc_ts_from_rpm(self, rpm: float) -> float:
        return calc_ts_from_rpm(self.diam_mm, rpm)

    def calc_rpm_from_ts(self, ts: float) -> float:
        return calc_rpm_from_ts(self.diam_mm, ts)

    def rpm_limit(self) -> float:
        if self.master == MasterMode.RPM:
            return self.clamp_rpm(self.rpm_set)

        return self.clamp_rpm(self.calc_rpm_from_ts(self.ts_mm_min))

    # ---------------------------------------------------------
    # Feedback helpers
    # ---------------------------------------------------------
    def push_action_feedback(self, text: str, now: float):
        self.action_feedback_text = text
        self.action_feedback_until = now + self.cfg.action_feedback_ttl_s

    def _clear_expired_action_feedback(self, now: float):
        if self.action_feedback_text and now >= self.action_feedback_until:
            self.action_feedback_text = ""
            self.action_feedback_until = 0.0

    def set_transport_info(self, text: str):
        self.transport_info_text = text

    def active_banner(self) -> BannerMessage:
        if self.estop_latched:
            return BannerMessage(
                level=FeedbackLevel.ALARM,
                text="Emergency stop active",
            )

        if self.fault_code == FaultCode.TRANSPORT_LOST:
            return BannerMessage(
                level=FeedbackLevel.ALARM,
                text="Hardware connection lost",
            )

        if self.fault_code == FaultCode.INPUT_TIMEOUT:
            return BannerMessage(
                level=FeedbackLevel.ALARM,
                text="No pedal input received in time",
            )

        if self.pedal_start_interlock_active or self.start_interlock_check_pending:
            return BannerMessage(
                level=FeedbackLevel.WARNING,
                text="Return pedal to start position",
            )

        return BannerMessage(level=FeedbackLevel.NONE, text="")

    def status_text(self) -> str:
        if not self.power_on:
            return "Power Off"

        if self.estop_latched:
            return "Emergency Stop"

        if self.state == MachineState.FAULT:
            return "Fault"

        if self.state == MachineState.LOCKED:
            return "Locked"

        if self.state == MachineState.RUN:
            return "Running"

        if self.state == MachineState.READY:
            return "Ready"

        return self.state.value

    def info_text(self) -> str:
        if self.transport_info_text:
            return self.transport_info_text

        if self.transport_connected and self.transport_name:
            return f"Connected: {self.transport_name}"

        if self.hardware_pedal_enabled:
            return "Waiting for hardware"

        return "UI-only mode"

    # ---------------------------------------------------------
    # Runtime feedback selection
    # ---------------------------------------------------------
    def rpm_actual_value(self) -> float:
        if (
            self.rpm_feedback is not None
            and self.rpm_feedback_at is not None
            and (self._now - self.rpm_feedback_at) <= self.cfg.feedback_hold_s
        ):
            return self.rpm_feedback

        return self.rpm_command

    def angle_actual_value(self) -> float:
        if (
            self.angle_feedback_deg is not None
            and self.angle_feedback_at is not None
            and (self._now - self.angle_feedback_at) <= self.cfg.feedback_hold_s
        ):
            return self.angle_feedback_deg % 360.0

        return self.angle_sim_deg % 360.0

    # ---------------------------------------------------------
    # Transport events
    # ---------------------------------------------------------
    def mark_transport_connected(self, connection_name: str, now: float):
        self.transport_connected = True
        self.transport_name = connection_name
        self.transport_info_text = f"Connected to {connection_name}"

        if self.fault_code in {FaultCode.TRANSPORT_LOST, FaultCode.INPUT_TIMEOUT}:
            self.fault_code = FaultCode.NONE

        self.push_action_feedback("Hardware connected", now)

    def mark_transport_disconnected(self, reason: str, now: float):
        self.transport_connected = False
        self.transport_info_text = reason
        self.transport_name = ""

        if self.power_on and self.hardware_pedal_enabled:
            self.fault_code = FaultCode.TRANSPORT_LOST
            self.state = MachineState.FAULT
            self.rpm_command = 0.0
            self.stepper_speed = 0.0

        self.push_action_feedback("Hardware disconnected", now)

    # ---------------------------------------------------------
    # Power / estop / safety
    # ---------------------------------------------------------
    def _reset_runtime_state(self):
        self.rpm_command = 0.0
        self.stepper_speed = 0.0
        self.heel_latch = False
        self._heel_pending = False
        self.pedal = 0.0
        self.rpm_feedback = None
        self.rpm_feedback_at = None
        self.angle_feedback_deg = None
        self.angle_feedback_at = None
        self.last_input_at = None

    def set_power(self, on: bool, now: float):
        self._now = now
        self.power_on = on

        if not on:
            self.state = MachineState.OFF
            self.fault_code = FaultCode.NONE
            self.estop_latched = False
            self.start_interlock_check_pending = False
            self.pedal_start_interlock_active = False
            self._reset_runtime_state()
            self.transport_info_text = "Power Off"
            return

        self.focus = Focus.RPM
        self.display2_mode = Focus.DIAM
        self.direction = 1
        self._reset_runtime_state()

        if self.hardware_pedal_enabled:
            self.state = MachineState.LOCKED
            self.start_interlock_check_pending = True
            self.pedal_start_interlock_active = False
            self.transport_info_text = "Checking pedal start position..."
        else:
            self.state = MachineState.READY
            self.start_interlock_check_pending = False
            self.pedal_start_interlock_active = False

        self.push_action_feedback("System powered on", now)

    def estop_press_or_release(self, now: float):
        self._now = now

        if not self.power_on:
            return

        if not self.estop_latched:
            self.estop_latched = True
            self.state = MachineState.ESTOP
            self.rpm_command = 0.0
            self.stepper_speed = 0.0
            self.pedal = 0.0
            self.heel_latch = False
            self._heel_pending = False
            self.push_action_feedback("Emergency stop pressed", now)
            return

        self.estop_latched = False
        self.push_action_feedback("Emergency stop released", now)

        if self.fault_code != FaultCode.NONE:
            self.state = MachineState.FAULT
        elif self.pedal_start_interlock_active or self.start_interlock_check_pending:
            self.state = MachineState.LOCKED
        else:
            self.state = MachineState.READY

    # ---------------------------------------------------------
    # Pedal start interlock
    # ---------------------------------------------------------
    def _pedal_percent(self) -> float:
        return self.pedal * 100.0

    def _pedal_is_in_start_zone(self) -> bool:
        return self._pedal_percent() <= self.cfg.pedal_zero_threshold_percent

    def _update_pedal_start_interlock(self):
        if not self.power_on or not self.hardware_pedal_enabled:
            return

        if self.start_interlock_check_pending:
            self.start_interlock_check_pending = False

            if self._pedal_is_in_start_zone():
                self.pedal_start_interlock_active = False
                if not self.estop_latched and self.fault_code == FaultCode.NONE:
                    self.state = MachineState.READY
            else:
                self.pedal_start_interlock_active = True
                self.state = MachineState.LOCKED
            return

        if self.pedal_start_interlock_active and self._pedal_is_in_start_zone():
            self.pedal_start_interlock_active = False
            if not self.estop_latched and self.fault_code == FaultCode.NONE:
                self.state = MachineState.READY

    # ---------------------------------------------------------
    # Input / external feedback
    # ---------------------------------------------------------
    def set_pedal_from_percent(self, value_percent: int, now: float):
        self._now = now
        self.pedal = clamp(value_percent / 100.0, 0.0, 1.0)
        self.last_input_at = now
        self._update_pedal_start_interlock()

        if self.fault_code == FaultCode.INPUT_TIMEOUT:
            self.fault_code = FaultCode.NONE

    def apply_hardware_input(self, packet: HardwareInput, now: float):
        self._now = now

        touched = False

        if packet.pedal_percent is not None:
            self.pedal = clamp(packet.pedal_percent / 100.0, 0.0, 1.0)
            touched = True
            self._update_pedal_start_interlock()

        if packet.rpm_actual is not None:
            self.rpm_feedback = float(packet.rpm_actual)
            self.rpm_feedback_at = now
            touched = True

        if packet.angle_deg is not None:
            self.angle_feedback_deg = float(packet.angle_deg)
            self.angle_feedback_at = now
            touched = True

        if touched:
            self.last_input_at = now
            if self.fault_code in {FaultCode.INPUT_TIMEOUT, FaultCode.TRANSPORT_LOST}:
                self.fault_code = FaultCode.NONE

    # ---------------------------------------------------------
    # User actions
    # ---------------------------------------------------------
    def can_change_direction(self) -> bool:
        return (
            self.power_on
            and not self.estop_latched
            and self.fault_code == FaultCode.NONE
            and not self.pedal_start_interlock_active
            and not self.start_interlock_check_pending
            and abs(self.rpm_actual_value()) < self.cfg.direction_change_rpm_thresh
        )

    def toggle_direction(self, now: float):
        self._now = now

        if not self.power_on:
            return

        if self.can_change_direction():
            self.direction *= -1
            text = "Direction set to CW" if self.direction == 1 else "Direction set to CCW"
            self.push_action_feedback(text, now)
        else:
            self.push_action_feedback("Direction change blocked until near stop", now)

    def heel_press(self, now: float):
        self._now = now

        if not self.power_on or self.estop_latched or self.fault_code != FaultCode.NONE:
            return

        if self.pedal_start_interlock_active or self.start_interlock_check_pending:
            self.push_action_feedback("Return pedal to start before running", now)
            return

        if self._heel_pending and (now - self._heel_pending_t0) <= self.cfg.double_heel_window_s:
            self._heel_pending = False

            if self.can_change_direction():
                self.direction *= -1
                text = "Direction set to CW" if self.direction == 1 else "Direction set to CCW"
                self.push_action_feedback(f"Double heel: {text}", now)
            else:
                self.push_action_feedback("Double heel ignored: slow down before direction change", now)
            return

        self._heel_pending = True
        self._heel_pending_t0 = now
        self.push_action_feedback("Heel pressed", now)

    def _resolve_heel_pending_if_needed(self, now: float):
        if not self._heel_pending:
            return

        if (now - self._heel_pending_t0) > self.cfg.double_heel_window_s:
            self._heel_pending = False
            self.heel_latch = not self.heel_latch

            if self.heel_latch:
                self.push_action_feedback("Heel latch enabled", now)
            else:
                self.push_action_feedback("Heel latch disabled", now)

    def encoder_push(self, now: float):
        self._now = now

        if self.focus == Focus.RPM:
            self.focus = Focus.DIAM
            self.display2_mode = Focus.DIAM
            self.push_action_feedback("Editing diameter", now)
            return

        if self.focus == Focus.DIAM:
            self.focus = Focus.TS
            self.display2_mode = Focus.TS

            if self.master == MasterMode.RPM:
                self.ts_mm_min = self.calc_ts_from_rpm(self.rpm_set)

            self.push_action_feedback("Editing travel speed", now)
            return

        self.focus = Focus.RPM

        if self.master == MasterMode.TS and self.diam_mm > 0:
            self.rpm_set = self.clamp_rpm(self.calc_rpm_from_ts(self.ts_mm_min))

        self.push_action_feedback("Editing RPM", now)

    def encoder_step(self, steps: int, mult: int, now: float):
        self._now = now

        if not self.power_on or self.estop_latched or self.fault_code != FaultCode.NONE:
            return

        if self.pedal_start_interlock_active or self.start_interlock_check_pending:
            return

        # mult kommer fra components.py:
        # langsomt = 1, hurtigere = større værdi.
        # Her bruger vi max factor 2, så hurtig drejning ikke bliver for voldsom.
        factor = 2 if int(mult) > 1 else 1

        if self.focus == Focus.RPM:
            delta = steps * 0.1 * factor
            self.rpm_set = self.clamp_rpm(self.rpm_set + delta)
            self.master = MasterMode.RPM
            return

        if self.focus == Focus.DIAM:
            delta = steps * 0.5 * factor
            self.diam_mm = self.clamp_d(self.diam_mm + delta)
            return

        if self.focus == Focus.TS:
            delta = steps * 1.0 * factor
            self.ts_mm_min = max(0.0, self.ts_mm_min + delta)
            self.master = MasterMode.TS

    def zero_angle(self, now: float):
        self._now = now
        self.angle_sim_deg = 0.0
        self.angle_feedback_deg = 0.0
        self.angle_feedback_at = now
        self.push_action_feedback("Angle zeroed", now)

    # ---------------------------------------------------------
    # Failsafe logic
    # ---------------------------------------------------------
    def _update_fault_state(self, now: float):
        if not self.power_on:
            self.fault_code = FaultCode.NONE
            return

        if not self.hardware_pedal_enabled:
            return

        if not self.transport_connected:
            self.fault_code = FaultCode.TRANSPORT_LOST
            return

        if self.last_input_at is None:
            return

        if (now - self.last_input_at) > self.cfg.input_timeout_s:
            self.fault_code = FaultCode.INPUT_TIMEOUT
            return

        if self.fault_code in {FaultCode.TRANSPORT_LOST, FaultCode.INPUT_TIMEOUT}:
            self.fault_code = FaultCode.NONE

    # ---------------------------------------------------------
    # Main update
    # ---------------------------------------------------------
    def update(self, now: float):
        self._now = now
        self._clear_expired_action_feedback(now)

        if not self.power_on:
            self.state = MachineState.OFF
            self.rpm_command = 0.0
            self.stepper_speed = 0.0
            return

        self._update_fault_state(now)

        if self.estop_latched:
            self.state = MachineState.ESTOP
            self.rpm_command = 0.0
            self.stepper_speed = 0.0
            return

        if self.fault_code != FaultCode.NONE:
            self.state = MachineState.FAULT
            self.rpm_command = 0.0
            self.stepper_speed = 0.0
            return

        if self.start_interlock_check_pending or self.pedal_start_interlock_active:
            self.state = MachineState.LOCKED
            self.rpm_command = 0.0
            self.stepper_speed = 0.0
            return

        self._resolve_heel_pending_if_needed(now)

        effective_pedal = 1.0 if self.heel_latch else self.pedal
        target_rpm = effective_pedal * self.rpm_limit()

        max_delta = self.cfg.ramp_rpm_per_s * self.cfg.dt

        if self.rpm_command < target_rpm:
            self.rpm_command = min(self.rpm_command + max_delta, target_rpm)
        elif self.rpm_command > target_rpm:
            self.rpm_command = max(self.rpm_command - max_delta, target_rpm)

        self.state = MachineState.RUN if self.rpm_command > 0.01 else MachineState.READY

        self.angle_sim_deg = (
            self.angle_sim_deg + self.direction * self.rpm_command * 6.0 * self.cfg.dt
        ) % 360.0

        self.stepper_speed = self.rpm_command * self.cfg.stepper_scale
        self.stepper_acc = self.cfg.default_stepper_acc

    # ---------------------------------------------------------
    # Presentation helpers
    # ---------------------------------------------------------
    def rpm_display_value(self) -> float:
        if self.state == MachineState.RUN:
            return self.rpm_actual_value()

        return self.rpm_limit() if self.master == MasterMode.TS else self.rpm_set

    def rpm_is_calculated(self) -> bool:
        return self.master == MasterMode.TS

    def display2_title_and_value(self) -> tuple[str, float, bool]:
        if self.display2_mode == Focus.DIAM:
            return "Diameter [mm]", self.diam_mm, False

        if self.master == MasterMode.RPM:
            return "Travel speed [mm/min]", self.calc_ts_from_rpm(self.rpm_set), True

        return "Travel speed [mm/min]", self.ts_mm_min, False

    # ---------------------------------------------------------
    # Outgoing hardware command
    # ---------------------------------------------------------
    def build_hardware_command(self) -> HardwareCommand:
        return HardwareCommand(
            stepper_speed=self.stepper_speed,
            stepper_acc=self.stepper_acc,
            power_on=self.power_on,
            estop=self.estop_latched,
            direction=self.direction,
        )