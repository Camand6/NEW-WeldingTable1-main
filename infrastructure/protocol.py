from dataclasses import dataclass

from domain.types import HardwareCommand, HardwareInput


@dataclass(frozen=True)
class ParsedSerialLine:
    hardware_input: HardwareInput | None = None
    info_text: str | None = None


def parse_serial_line(line: str) -> ParsedSerialLine | None:
    """
    Understøtter foreløbigt:
    A) ID:TABLE1;PEDPOS:45;RPM:3.2;ANGLE:125.0;STATUS:TEXT
    B) I1234,P45
    """
    line = line.strip()
    if not line:
        return None

    # Format A
    if ";" in line and ":" in line:
        pedal_percent = None
        rpm_actual = None
        angle_deg = None
        info_text = None

        try:
            for part in line.split(";"):
                if ":" not in part:
                    continue

                key, value = part.split(":", 1)
                key = key.strip().upper()
                value = value.strip()

                if key == "PEDPOS":
                    pedal_percent = int(float(value))
                elif key == "RPM":
                    rpm_actual = float(value)
                elif key == "ANGLE":
                    angle_deg = float(value)
                elif key == "STATUS":
                    info_text = value

            hardware_input = None
            if any(v is not None for v in [pedal_percent, rpm_actual, angle_deg]):
                hardware_input = HardwareInput(
                    pedal_percent=pedal_percent,
                    rpm_actual=rpm_actual,
                    angle_deg=angle_deg,
                )

            if hardware_input is None and not info_text:
                return None

            return ParsedSerialLine(
                hardware_input=hardware_input,
                info_text=info_text,
            )

        except (ValueError, IndexError):
            return None

    # Format B
    if "," in line:
        try:
            pedal_percent = None

            for part in line.split(","):
                part = part.strip()

                if part.startswith("P") and len(part) > 1:
                    pedal_percent = int(float(part[1:]))

            if pedal_percent is None:
                return None

            return ParsedSerialLine(
                hardware_input=HardwareInput(pedal_percent=pedal_percent),
                info_text=None,
            )

        except (ValueError, IndexError):
            return None

    return None


def build_tx_line(command: HardwareCommand) -> str:
    speed = int(round(float(command.stepper_speed)))
    acc = int(round(float(command.stepper_acc)))
    power = 1 if command.power_on else 0
    estop = 1 if command.estop else 0
    direction = int(command.direction)

    return f"SPEED:{speed};ACC:{acc};PWR:{power};ESTOP:{estop};DIR:{direction}\n"