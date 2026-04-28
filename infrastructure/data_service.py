import math
import time
from queue import Empty, Queue

import serial
import serial.tools.list_ports

from domain.types import HardwareCommand
from infrastructure.protocol import build_tx_line, parse_serial_line
from infrastructure.transport import TransportEvent, TransportEventType


BAUD_RATE = 115200
TX_INTERVAL_SECONDS = 0.10
SERIAL_TIMEOUT_SECONDS = 0.50
SERIAL_RESET_DELAY_SECONDS = 2.0


def run_data_service(
    rx_queue: Queue,
    tx_queue: Queue,
    mode: str,
    stop_event,
):
    if mode == "virtual_hardware":
        _run_mock_loop(rx_queue, tx_queue, stop_event)
        return

    if mode == "real_hardware":
        _run_serial_loop(rx_queue, tx_queue, stop_event)
        return


def _run_mock_loop(rx_queue: Queue, tx_queue: Queue, stop_event):
    rx_queue.put(TransportEvent(
        event_type=TransportEventType.CONNECTED,
        message="Simulation mode",
        connection_name="virtual_hardware",
    ))

    t0 = time.monotonic()

    while not stop_event.is_set():
        t = time.monotonic() - t0
        pedal_percent = int((math.sin(t * 0.5) + 1.0) * 50.0)

        from domain.types import HardwareInput
        rx_queue.put(HardwareInput(pedal_percent=pedal_percent))

        _drain_tx_queue_keep_latest(tx_queue, None)
        time.sleep(0.10)


def _run_serial_loop(rx_queue: Queue, tx_queue: Queue, stop_event):
    while not stop_event.is_set():
        port_name = _find_first_serial_port(rx_queue)
        if not port_name:
            time.sleep(1.0)
            continue

        try:
            with serial.Serial(
                port=port_name,
                baudrate=BAUD_RATE,
                timeout=SERIAL_TIMEOUT_SECONDS,
                write_timeout=SERIAL_TIMEOUT_SECONDS,
            ) as ser:
                time.sleep(SERIAL_RESET_DELAY_SECONDS)
                ser.reset_input_buffer()
                ser.reset_output_buffer()

                rx_queue.put(TransportEvent(
                    event_type=TransportEventType.CONNECTED,
                    message=f"Connected to {port_name}",
                    connection_name=port_name,
                ))

                print(f"CONNECTED: {port_name}")

                last_tx_time = 0.0
                latest_tx_command: HardwareCommand | None = None

                while not stop_event.is_set():
                    _read_one_line(ser, rx_queue)

                    latest_tx_command = _drain_tx_queue_keep_latest(tx_queue, latest_tx_command)

                    now = time.monotonic()
                    if latest_tx_command is not None and (now - last_tx_time) >= TX_INTERVAL_SECONDS:
                        try:
                            ser.write(build_tx_line(latest_tx_command).encode("utf-8"))
                        except serial.SerialTimeoutException:
                            pass

                        last_tx_time = now
                        latest_tx_command = None

        except (serial.SerialException, OSError) as exc:
            print(f"SERIAL ERROR: {exc}")
            rx_queue.put(TransportEvent(
                event_type=TransportEventType.DISCONNECTED,
                message="Lost connection. Re-scanning...",
            ))
            time.sleep(1.0)


def _find_first_serial_port(rx_queue: Queue) -> str | None:
    ports = list(serial.tools.list_ports.comports())

    if not ports:
        rx_queue.put(TransportEvent(
            event_type=TransportEventType.INFO,
            message="No serial port found",
        ))
        return None

    for p in ports:
        rx_queue.put(TransportEvent(
            event_type=TransportEventType.SCANNING,
            message=f"Checking {p.device}...",
        ))

        description = str(getattr(p, "description", ""))
        manufacturer = str(getattr(p, "manufacturer", ""))
        print(f"PORT FOUND: {p.device} | {description} | {manufacturer}")

        text = f"{p.device} {description} {manufacturer}".lower()

        if (
            "usb serial" in text
            or "arduino" in text
            or "wch" in text
            or "ch340" in text
            or "cp210" in text
            or "ftdi" in text
            or "pico" in text
            or "rp2040" in text
        ):
            return p.device

    return ports[0].device if ports else None


def _read_one_line(ser: serial.Serial, rx_queue: Queue):
    try:
        raw = ser.readline()
        if not raw:
            return

        line = raw.decode("utf-8", errors="ignore").strip()
        if not line:
            return

        print(f"RAW SERIAL: {line}")

        parsed = parse_serial_line(line)
        if not parsed:
            return

        if parsed.info_text:
            rx_queue.put(TransportEvent(
                event_type=TransportEventType.INFO,
                message=parsed.info_text,
            ))

        if parsed.hardware_input:
            rx_queue.put(parsed.hardware_input)

    except (serial.SerialException, OSError):
        raise


def _drain_tx_queue_keep_latest(
    tx_queue: Queue,
    current_latest: HardwareCommand | None,
) -> HardwareCommand | None:
    latest = current_latest

    while True:
        try:
            latest = tx_queue.get_nowait()
        except Empty:
            break

    return latest