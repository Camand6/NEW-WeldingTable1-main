from dataclasses import dataclass
from enum import Enum


class TransportEventType(str, Enum):
    SCANNING = "SCANNING"
    CONNECTED = "CONNECTED"
    DISCONNECTED = "DISCONNECTED"
    INFO = "INFO"


@dataclass(frozen=True)
class TransportEvent:
    event_type: TransportEventType
    message: str = ""
    connection_name: str | None = None