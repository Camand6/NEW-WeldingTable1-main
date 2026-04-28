import queue
import sys
import threading
import time

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from application.runtime import build_runtime_config
from domain.model import WeldTable
from domain.types import HardwareInput
from infrastructure.data_service import run_data_service
from infrastructure.transport import TransportEvent, TransportEventType
from ui.components import MainWindow
from ui.view_state import build_view_state


class AppController:
    """
    MVC controller.
    - Oversætter UI-events til model-kald
    - Oversætter hardware/transport events til model-kald
    - Kalder model.update()
    - Renderer ViewState til view
    """

    def __init__(self):
        self.runtime = build_runtime_config()

        self.qt_app = QApplication(sys.argv)
        self.model = WeldTable()

        hardware_pedal_mode = self.runtime.input_mode == "real_hardware"
        self.model.set_hardware_pedal_mode(hardware_pedal_mode)

        self.show_onscreen_controls = self.runtime.input_mode in {
            "ui_only",
            "virtual_hardware",
        }

        self.view = MainWindow(show_onscreen_controls=self.show_onscreen_controls)
        self.view.connect_controller(self)

        self.rx_queue: queue.Queue = queue.Queue()
        self.tx_queue: queue.Queue = queue.Queue()

        self.data_thread: threading.Thread | None = None
        self.data_stop = threading.Event()

        if self.runtime.input_mode in {"real_hardware", "virtual_hardware"}:
            self.data_thread = threading.Thread(
                target=run_data_service,
                kwargs={
                    "rx_queue": self.rx_queue,
                    "tx_queue": self.tx_queue,
                    "mode": self.runtime.input_mode,
                    "stop_event": self.data_stop,
                },
                daemon=True,
            )

        now = time.monotonic()

        if self.runtime.input_mode == "real_hardware":
            self.model.set_power(True, now=now)
            self.model.push_action_feedback("Hardware mode active", now=now)

            if self.runtime.force_pedal_zero:
                self.model.set_pedal_from_percent(0, now=now)
                self.model.push_action_feedback("TEST: pedal forced to 0%", now=now)

        self.timer = QTimer()
        self.timer.timeout.connect(self.update_loop)
        self.timer.start(int(self.model.cfg.dt * 1000))

    # -------------------------------------------------
    # UI events
    # -------------------------------------------------
    def handle_power_toggled(self, checked: bool):
        now = time.monotonic()
        self.model.set_power(checked, now=now)

        if checked and self.runtime.force_pedal_zero:
            self.model.set_pedal_from_percent(0, now=now)

    def handle_knob_steps(self, steps: int, mult: int):
        self.model.encoder_step(steps, mult, now=time.monotonic())

    def handle_knob_push(self):
        self.model.encoder_push(now=time.monotonic())

    def handle_pedal_changed(self, value: int):
        if self.runtime.force_pedal_zero:
            value = 0

        self.model.set_pedal_from_percent(value, now=time.monotonic())

    def handle_heel_clicked(self):
        self.model.heel_press(now=time.monotonic())

    def handle_estop_clicked(self):
        self.model.estop_press_or_release(now=time.monotonic())

    def handle_direction_clicked(self):
        self.model.toggle_direction(now=time.monotonic())

    def handle_zero_clicked(self):
        self.model.zero_angle(now=time.monotonic())

    # -------------------------------------------------
    # Transport / hardware events
    # -------------------------------------------------
    def _handle_transport_event(self, event: TransportEvent, now: float):
        if event.event_type == TransportEventType.SCANNING:
            self.model.set_transport_info(event.message)

        elif event.event_type == TransportEventType.CONNECTED:
            self.model.mark_transport_connected(
                connection_name=event.connection_name or "serial",
                now=now,
            )

            if self.runtime.force_pedal_zero:
                self.model.set_pedal_from_percent(0, now=now)
                self.model.push_action_feedback("TEST: pedal forced to 0%", now=now)

        elif event.event_type == TransportEventType.DISCONNECTED:
            self.model.mark_transport_disconnected(
                reason=event.message or "Connection lost",
                now=now,
            )

        elif event.event_type == TransportEventType.INFO:
            self.model.set_transport_info(event.message)

    def _handle_hardware_input(self, payload: HardwareInput, now: float):
        if self.runtime.force_pedal_zero:
            payload = HardwareInput(
                pedal_percent=0,
                rpm_actual=payload.rpm_actual,
                angle_deg=payload.angle_deg,
            )

        self.model.apply_hardware_input(payload, now=now)

    def update_model_from_rx_queue(self):
        now = time.monotonic()

        while not self.rx_queue.empty():
            try:
                item = self.rx_queue.get_nowait()
            except queue.Empty:
                break

            if isinstance(item, TransportEvent):
                self._handle_transport_event(item, now)
            elif isinstance(item, HardwareInput):
                self._handle_hardware_input(item, now)

    def enqueue_tx_command(self):
        while not self.tx_queue.empty():
            try:
                self.tx_queue.get_nowait()
            except queue.Empty:
                break

        self.tx_queue.put(self.model.build_hardware_command())

    # -------------------------------------------------
    # Main loop
    # -------------------------------------------------
    def update_loop(self):
        if self.runtime.input_mode in {"real_hardware", "virtual_hardware"}:
            self.update_model_from_rx_queue()

        now = time.monotonic()

        if self.runtime.force_pedal_zero and self.model.power_on:
            self.model.set_pedal_from_percent(0, now=now)

        self.model.update(now=now)

        if (
            self.runtime.input_mode in {"real_hardware", "virtual_hardware"}
            and self.runtime.connected_device_role == "controller"
        ):
            self.enqueue_tx_command()

        state = build_view_state(self.model)
        self.view.render(state)

    def run(self):
        if self.data_thread is not None:
            self.data_thread.start()

        self.view.show()
        self.qt_app.exec()
        self.data_stop.set()