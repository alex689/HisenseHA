"""Helpers for the product functions returned by AIHome."""

from dataclasses import dataclass


def records(items):
    """Read the object entries in an AIHome array."""
    if not isinstance(items, list):
        return []
    return [item for item in items if isinstance(item, dict)]


def known_bool(value):
    """Parse a reported boolean, including the string forms used by AIHome."""
    text = str(value).strip().lower()
    if text in ("1", "on", "true"):
        return True
    if text in ("0", "off", "false"):
        return False
    return None


def command_parameters(function):
    """Resolve the command and the attributes required to call it."""
    action = function.get("action")
    if isinstance(action, list):
        action = next(iter(action), None)
    if not isinstance(action, dict):
        return None
    command = action.get("command")
    params = records(action.get("params"))
    required = [param for param in params if str(param.get("optional")) != "1"]
    attributes = tuple(param.get("attribute") for param in (required or params))
    if (
        not isinstance(command, str) or not command or not attributes
        or any(not isinstance(attribute, str) or not attribute for attribute in attributes)
    ):
        return None
    return command, attributes


@dataclass(frozen=True)
class DeviceFunctionAction:
    command: str
    attribute: str

    @classmethod
    def from_function(cls, function):
        """Resolve one attribute that can be written independently."""
        action = command_parameters(function)
        if action is None or len(action[1]) != 1:
            return None
        command, (attribute,) = action
        return cls(command, attribute)
