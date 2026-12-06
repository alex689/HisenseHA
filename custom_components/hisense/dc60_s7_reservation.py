"""Daily reservation fields from the DC60-S7 control page."""

from datetime import time

FEATURES = frozenset(("reservation", "reservation_time", "reservation_temperature"))
MIN_TEMPERATURE = 30
MAX_TEMPERATURE = 75

# Indexes in getDeviceLogicalStatusArray and commands in uploadRemoteLogicCmd.
_RESERVATION_SWITCH = 1
_SET_TEMPERATURE_INDEX = 4
_RESERVATION_HOUR = 7
_RESERVATION_MINUTE = 8
_SET_RESERVATION_SWITCH = 2
_SET_TEMPERATURE = 5
_SET_RESERVATION_HOUR = 8
_SET_RESERVATION_MINUTE = 9


def read_reservation(status: str) -> dict:
    """Read the daily slot while preserving the protocol's field positions."""
    fields = status.split(",")
    if len(fields) <= _RESERVATION_MINUTE:
        return {}

    def read_integer(index):
        try:
            return int(fields[index])
        except ValueError:
            return None

    enabled = read_integer(_RESERVATION_SWITCH)
    hour = read_integer(_RESERVATION_HOUR)
    minute = read_integer(_RESERVATION_MINUTE)
    temperature = read_integer(_SET_TEMPERATURE_INDEX)
    deadline = None
    if hour is not None and minute is not None and 0 <= hour <= 23 and 0 <= minute <= 59:
        deadline = time(hour, minute)
    return {
        "reservation": enabled == 1 if enabled in (0, 1, 2) else None,
        "reservation_time": deadline,
        "reservation_temperature": temperature if valid_temperature(temperature) else None,
    }


def valid_time(value) -> bool:
    return isinstance(value, time) and value.tzinfo is None and not (value.second or value.microsecond)


def valid_temperature(value) -> bool:
    return (
        type(value) in (int, float)
        and MIN_TEMPERATURE <= value <= MAX_TEMPERATURE
        and int(value) == value
    )


def load_draft(data) -> dict:
    """Restore settings prepared before enabling the reservation."""
    if not isinstance(data, dict):
        return {}
    draft = {}
    try:
        deadline = time.fromisoformat(data.get("reservation_time") or "")
    except (TypeError, ValueError):
        deadline = None
    if valid_time(deadline):
        draft["reservation_time"] = deadline
    if valid_temperature(temperature := data.get("reservation_temperature")):
        draft["reservation_temperature"] = int(temperature)
    return draft


def reservation_commands(enabled: bool, deadline: time, temperature: int | None = None) -> list[tuple[int, int]]:
    """Write the switch and clock together, optionally with a new setpoint."""
    commands = []
    if temperature is not None:
        commands.append((_SET_TEMPERATURE, temperature))
    commands.extend((
        (_SET_RESERVATION_SWITCH, 1 if enabled else 2),
        (_SET_RESERVATION_HOUR, deadline.hour),
        (_SET_RESERVATION_MINUTE, deadline.minute),
    ))
    return commands
