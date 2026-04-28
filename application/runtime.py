import time
from dataclasses import dataclass


PREFERRED_MODE = "auto"
# PREFERRED_MODE = "ui_only"
# PREFERRED_MODE = "virtual_hardware"
# PREFERRED_MODE = "real_hardware"

AUTO_DETECT_RETRIES = 8
AUTO_DETECT_DELAY_SECONDS = 0.75

CONNECTED_DEVICE_ROLE = "controller"
# CONNECTED_DEVICE_ROLE = "pedal_only"

# --------------------------------------------------
# Test/debug
# --------------------------------------------------
# True = modellen får altid pedal = 0%.
# Bruges kun mens HC-12/pedal ikke er færdigtestet.
FORCE_PEDAL_ZERO = True


@dataclass(frozen=True)
class RuntimeConfig:
    input_mode: str
    connected_device_role: str
    force_pedal_zero: bool


def list_serial_ports():
    try:
        import serial.tools.list_ports
        return list(serial.tools.list_ports.comports())
    except Exception:
        return []


def looks_like_relevant_hardware(port_info) -> bool:
    text = " ".join([
        str(getattr(port_info, "device", "")),
        str(getattr(port_info, "description", "")),
        str(getattr(port_info, "manufacturer", "")),
        str(getattr(port_info, "product", "")),
        str(getattr(port_info, "hwid", "")),
    ]).lower()

    keywords = [
        "arduino",
        "wch",
        "ch340",
        "ch341",
        "cp210",
        "silicon labs",
        "ftdi",
        "usb serial",
        "pico",
        "rp2040",
        "ttyusb",
        "ttyacm",
    ]
    return any(keyword in text for keyword in keywords)


def detect_real_hardware_once(verbose: bool = False) -> bool:
    ports = list_serial_ports()

    if verbose:
        if not ports:
            print("Ingen serial-porte fundet i denne scanning.")
        else:
            print("Fundne serial-porte:")
            for p in ports:
                print(
                    f"  - {getattr(p, 'device', '')} | "
                    f"{getattr(p, 'description', '')} | "
                    f"{getattr(p, 'manufacturer', '')}"
                )

    for p in ports:
        if looks_like_relevant_hardware(p):
            if verbose:
                print(f"Relevant hardware matcher: {getattr(p, 'device', '')}")
            return True

    return False


def detect_real_hardware_with_retries(
    retries: int = AUTO_DETECT_RETRIES,
    delay_seconds: float = AUTO_DETECT_DELAY_SECONDS,
) -> bool:
    print("Starter hardware-detektion...")

    for attempt in range(1, retries + 1):
        print(f"Hardware-check {attempt}/{retries}...")
        found = detect_real_hardware_once(verbose=True)

        if found:
            return True

        if attempt < retries:
            time.sleep(delay_seconds)

    return False


def resolve_mode(preferred_mode: str) -> str:
    if preferred_mode == "auto":
        if detect_real_hardware_with_retries():
            print("🔌 Hardware fundet -> real_hardware")
            return "real_hardware"

        print("💻 Ingen hardware fundet -> ui_only")
        return "ui_only"

    return preferred_mode


def build_runtime_config() -> RuntimeConfig:
    input_mode = resolve_mode(PREFERRED_MODE)

    return RuntimeConfig(
        input_mode=input_mode,
        connected_device_role=CONNECTED_DEVICE_ROLE,
        force_pedal_zero=FORCE_PEDAL_ZERO,
    )