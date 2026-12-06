"""Optional storage water heater features advertised by the AIHome product."""

from dataclasses import dataclass, field
from datetime import time
import math
import re

from .device_functions import DeviceFunctionAction, command_parameters, known_bool, records

_FUNCTION_PREFIX = "connector.device.function."
_TANK_OPTION = {
    "single_tank": {"单胆", "半胆", "上胆", "一胆", "singletank", "uppertank"},
    "dual_tank": {"双胆", "全胆", "整胆", "两胆", "dualtank", "doubletank"},
}
_DUAL_TANK_SWITCH_NAMES = {"dualtankswitch", "doubletankswitch", "双胆加热", "双胆开关"}
_HOT_WATER_NAMES = {
    "可用热水", "可用热水量", "剩余热水", "剩余热水量", "可用热水量百分比",
    "剩余热水量百分比", "可用水量", "availablehotwater", "remaininghotwater", "hotwatervolume",
    "availablewatervolume", "remaininghotwatervolume",
}
_HOT_WATER_PERCENT_NAMES = {"availablewaterpercentage", "availablewaterpercent", "hotwaterremainpercent"} | {
    base + suffix
    for base in ("hotwater", "availablehotwater", "remaininghotwater", "usablehotwater", "hotwatervolume")
    for suffix in ("percent", "percentage")
}
_RESERVATION_SWITCH_NAMES = {
    "orderswitch", "reservationswitch", "reserveswitch", "appointmentswitch", "scheduleswitch",
    "预约", "预约开关", "用水预约", "预约加热", "预约加热开关",
}
_RESERVATION_TIME_NAMES = {
    "ordertime", "ordertimeminute", "reservetime", "reservetimeminute", "reservationtime",
    "appointmenttime", "schedulewatertime", "usewatertime", "waterusetime",
    "预约时间", "预约用水时间", "用水时间",
}
_RESERVATION_TEMPERATURE_NAMES = {
    "ordertemperature", "ordertemp", "orderwatertemperature", "orderwatertemp", "ordersettemperature",
    "reservetemperature", "reservetemp", "reservewatertemperature", "reservationtemperature",
    "reservationwatertemperature", "appointmenttemperature", "appointmentwatertemperature",
    "schedulewatertemperature", "usewatertemperature", "usewatertemp", "waterusetemperature", "waterusetemp",
    "预约温度", "预约用水温度", "用水温度", "预约目标温度", "预约水温",
}


def _normalized(value):
    return "".join(char for char in str(value or "").casefold() if char.isalnum())


def _function_names(function):
    action = command_parameters(function)
    command = action[0].removeprefix("connector.device.command.") if action else ""
    return {
        _normalized(str(function.get("code") or "").removeprefix(_FUNCTION_PREFIX)),
        _normalized(function.get("name")),
        _normalized(command).removeprefix("set"),
    }


def _number(value):
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (ValueError, TypeError, OverflowError):
        return None
    if not math.isfinite(number):
        return None
    return int(number) if number.is_integer() else number


def _bounds(definition):
    low_high = definition.get("value")
    if isinstance(low_high, str):
        low_high = low_high.strip().removeprefix("[").removesuffix("]").split(",")
    if not isinstance(low_high, list) or len(low_high) != 2:
        return None
    minimum, maximum = map(_number, low_high)
    if minimum is None or maximum is None or minimum >= maximum:
        return None
    return minimum, maximum


def _clock(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{1,2}:[0-9]{2}(:00)?", value):
        return None
    hour, minute = map(int, value.split(":")[:2])
    return time(hour, minute) if hour < 24 and minute < 60 else None


@dataclass(frozen=True)
class _Attribute:
    name: str
    definition: dict
    state_keys: tuple[str, ...]

    @classmethod
    def from_function(cls, function, attribute):
        definition = next(
            (item for item in records(function.get("attributes")) if item.get("code") == attribute),
            None,
        )
        if definition is None:
            return None
        state_keys = tuple(
            item["code"] for item in records(function.get("states"))
            if item.get("attribute") == attribute and isinstance(item.get("code"), str)
        )
        return cls(attribute, definition, state_keys or (attribute,))

    def read(self, states):
        return next((states[key] for key in self.state_keys if key in states), None)


@dataclass(frozen=True)
class _Choice:
    action: DeviceFunctionAction
    attribute: _Attribute
    commands: dict
    reported: dict

    @property
    def command(self):
        return self.action.command

    def read(self, states):
        return self.reported.get(str(self.attribute.read(states)).strip().casefold())

    def params(self, value):
        if value not in self.commands:
            return None
        return {self.action.attribute: self.commands[value]}


def _tank_option(option):
    names = {
        _normalized(option.get(key)).removesuffix("heating")
        for key in ("name", "stateName", "commandName", "code")
    }
    names |= {
        name.removesuffix("加热").removesuffix("速热").removesuffix("增容") for name in names
    }
    matching = [choice for choice, matches in _TANK_OPTION.items() if names & matches]
    return matching[0] if len(matching) == 1 else None


def _tank_choice(action, attribute, names):
    if str(attribute.definition.get("type")) not in ("3", "4"):
        return None
    commands = {}
    reported = {}
    for option in records(attribute.definition.get("value")):
        choice = _tank_option(option)
        code = option.get("code")
        if choice is None or not isinstance(code, str) or not code:
            continue
        commands[choice] = {"code": code}
        for raw in (code, option.get("value")):
            if raw is not None:
                reported[str(raw).strip().casefold()] = choice
    if commands.keys() == _TANK_OPTION.keys() and len({params["code"] for params in commands.values()}) == 2:
        return _Choice(action, attribute, commands, reported)
    if names & _DUAL_TANK_SWITCH_NAMES and (toggle := _switch_choice(action, attribute)) is not None:
        choices = {False: "single_tank", True: "dual_tank"}
        return _Choice(
            action, attribute,
            {choice: toggle.commands[value] for value, choice in choices.items()},
            {raw: choices[value] for raw, value in toggle.reported.items()},
        )
    return None


def _switch_choice(action, attribute):
    kind = str(attribute.definition.get("type"))
    if kind not in ("3", "4"):
        return None
    commands = {False: {"value": "0"}, True: {"value": "1"}} if kind == "3" else {}
    reported = {"0": False, "off": False, "false": False, "1": True, "on": True, "true": True}
    for option in records(attribute.definition.get("value")):
        code = option.get("code")
        state = known_bool(option.get("value"))
        if state is None:
            state = known_bool(code)
        if state is not None and isinstance(code, str) and code:
            commands[state] = {"code": code}
            reported[code.strip().casefold()] = state
    if len(commands) != 2:
        return None
    return _Choice(action, attribute, commands, reported)


@dataclass(frozen=True)
class ReservationTime:
    command: str
    fields: tuple[_Attribute, ...]
    format: str
    limits: tuple | None = None

    @classmethod
    def from_function(cls, function, states):
        action = command_parameters(function)
        if action is None:
            return None
        command, parameters = action
        fields = tuple(_Attribute.from_function(function, name) for name in parameters)
        if any(attribute is None for attribute in fields):
            return None
        return cls.from_fields(command, fields, function.get("desc"), states)

    @classmethod
    def from_fields(cls, command, fields, description, states):
        if len(fields) == 2:
            # A clock action may declare independent hour and minute parameters.
            hour = next((attr for attr in fields if _normalized(attr.name).removesuffix("s").endswith("hour")), None)
            minute = next((attr for attr in fields if _normalized(attr.name).removesuffix("s").endswith("minute")), None)
            if hour and minute:
                return cls(command, (hour, minute), "hour_minute")
            return None
        if len(fields) != 1:
            return None
        (attribute,) = fields
        limits = _bounds(attribute.definition)
        metadata = _normalized(" ".join(str(value or "") for value in (
            description, attribute.definition.get("suffix"), attribute.definition.get("value"),
        )))
        if any(word in metadata for word in ("倒计时", "延时", "countdown", "delay")):
            return None
        raw = attribute.read(states)
        if limits is None and (_clock(raw) is not None or "hhmm" in metadata or "时分" in metadata):
            with_seconds = "hhmmss" in metadata or isinstance(raw, str) and raw.count(":") == 2
            return cls(command, fields, "clock_seconds" if with_seconds else "clock")
        if limits and limits[1] == 2359 and "hhmm" in metadata:
            return cls(command, fields, "hhmm", limits)
        if limits and 0 <= limits[0] < limits[1] <= 1440:
            unit = _normalized(attribute.definition.get("suffix"))
            if limits[1] in (1439, 1440) or "minute" in _normalized(attribute.name) or unit in ("min", "minutes", "分钟"):
                return cls(command, fields, "minutes", limits)
        return None

    def read(self, states):
        raw = [attribute.read(states) for attribute in self.fields]
        if len(raw) == 1 and (clock := _clock(raw[0])) is not None:
            return clock
        if self.format in ("clock", "clock_seconds"):
            return None
        values = [_number(value) for value in raw]
        if any(not isinstance(value, int) for value in values):
            return None
        if self.format == "hour_minute":
            hour, minute = values
        else:
            hour, minute = divmod(values[0], 60 if self.format == "minutes" else 100)
        return time(hour, minute) if 0 <= hour < 24 and 0 <= minute < 60 else None

    def params(self, value):
        if not isinstance(value, time) or value.second or value.microsecond or value.tzinfo:
            return None
        if self.format == "hour_minute":
            parts = {}
            for field, part in zip(self.fields, (value.hour, value.minute)):
                limits = _bounds(field.definition)
                if limits and not limits[0] <= part <= limits[1]:
                    return None
                parts[field.name] = {"value": part}
            return parts
        if self.format in ("clock", "clock_seconds"):
            wire_value = value.isoformat(timespec="seconds" if self.format == "clock_seconds" else "minutes")
        elif self.format == "minutes":
            wire_value = value.hour * 60 + value.minute
        else:
            wire_value = value.hour * 100 + value.minute
        if self.limits and not self.limits[0] <= wire_value <= self.limits[1]:
            return None
        return {self.fields[0].name: {"value": wire_value}}


@dataclass(frozen=True)
class ReservationTemperature:
    action: DeviceFunctionAction
    attribute: _Attribute
    minimum: float
    maximum: float
    step: float
    fahrenheit: bool

    @property
    def command(self):
        return self.action.command

    @classmethod
    def from_attribute(cls, action, attribute):
        definition = attribute.definition
        kind = str(definition.get("type"))
        suffix = str(definition.get("suffix") or "").strip().upper()
        limits = _bounds(definition)
        if kind not in ("1", "2") or limits is None or suffix not in ("", "C", "°C", "℃", "F", "°F", "℉"):
            return None
        return cls(action, attribute, *limits, 1 if kind == "1" else 0.1, suffix in ("F", "°F", "℉"))

    def read(self, states):
        raw = _number(self.attribute.read(states))
        return raw if raw is not None and self.minimum <= raw <= self.maximum else None

    def params(self, value):
        raw = _number(value)
        if raw is None or not self.minimum <= raw <= self.maximum:
            return None
        steps = (raw - self.minimum) / self.step
        if not math.isclose(steps, round(steps), abs_tol=1e-6):
            return None
        return {self.action.attribute: {"value": raw}}


def _water_percent_keys(function):
    names = _function_names(function)
    keys = []
    for definition in records(function.get("attributes")):
        code = definition.get("code")
        if not isinstance(code, str) or not code:
            continue
        attribute = _Attribute.from_function(function, code)
        field_names = names | {_normalized(key) for key in (code, *attribute.state_keys)}
        suffix = str(definition.get("suffix") or "").strip()
        if field_names & _HOT_WATER_PERCENT_NAMES or (
            suffix in ("%", "％") and field_names & (_HOT_WATER_NAMES | {"热水量", "热水余量"})
        ):
            keys.extend(attribute.state_keys)
    return keys


def _shared_reservation(function, states):
    """Recognize reservation actions that require several saved settings together."""
    action = command_parameters(function)
    if action is None or len(action[1]) < 2:
        return {}
    command, parameters = action
    if not _function_names(function) & (
        _RESERVATION_SWITCH_NAMES | _RESERVATION_TIME_NAMES | _RESERVATION_TEMPERATURE_NAMES
        | {"order", "reservation", "heatingreservation", "waterreservation"}
    ):
        return {}
    group = {}
    time_fields = []
    for name in parameters:
        attribute = _Attribute.from_function(function, name)
        if attribute is None:
            return {}
        names = {_normalized(value) for value in (name, *attribute.state_keys)}
        field_action = DeviceFunctionAction(command, name)
        if names & _RESERVATION_SWITCH_NAMES and "reservation" not in group:
            group["reservation"] = _switch_choice(field_action, attribute)
        elif names & _RESERVATION_TEMPERATURE_NAMES and "reservation_temperature" not in group:
            group["reservation_temperature"] = ReservationTemperature.from_attribute(field_action, attribute)
        elif names & (_RESERVATION_TIME_NAMES | {"ordertimehour", "ordertimehours", "reservationhour", "reservationminute"}):
            time_fields.append(attribute)
        else:
            return {}
    if time_fields:
        group["reservation_time"] = ReservationTime.from_fields(command, tuple(time_fields), function.get("desc"), states)
    return group if len(group) > 1 and all(group.values()) else {}


@dataclass(frozen=True)
class StorageHeaterProfile:
    water_percent_keys: tuple[str, ...] = ()
    tank: _Choice | None = None
    reservation: _Choice | None = None
    reservation_time: ReservationTime | None = None
    reservation_temperature: ReservationTemperature | None = None
    shared_controls: dict = field(default_factory=dict)

    @property
    def controls(self):
        independent = {
            key: control for key, control in (
                ("heating_tank", self.tank),
                ("reservation", self.reservation),
                ("reservation_time", self.reservation_time),
                ("reservation_temperature", self.reservation_temperature),
            ) if control is not None
        }
        return {**{key: group[key] for key, group in self.shared_controls.items()}, **independent}

    def command_for(self, feature, value, status):
        control = self.controls.get(feature)
        if control is None:
            return None
        group = self.shared_controls.get(feature, {feature: control})
        params = {}
        for key, setting in group.items():
            part = setting.params(value if key == feature else status.get(key))
            if part is None:
                return None
            params.update(part)
        return control.command, params

    @classmethod
    def from_functions(cls, functions, states):
        water_keys = []
        tank = reservation = reservation_time = reservation_temperature = None
        for function in functions.values():
            water_keys.extend(_water_percent_keys(function))
            names = _function_names(function)
            if reservation_time is None and names & _RESERVATION_TIME_NAMES:
                reservation_time = ReservationTime.from_function(function, states)
            action = DeviceFunctionAction.from_function(function)
            attribute = _Attribute.from_function(function, action.attribute) if action else None
            if attribute is None:
                continue
            if tank is None:
                tank = _tank_choice(action, attribute, names)
            if reservation is None and names & _RESERVATION_SWITCH_NAMES:
                reservation = _switch_choice(action, attribute)
            if reservation_temperature is None and names & _RESERVATION_TEMPERATURE_NAMES:
                reservation_temperature = ReservationTemperature.from_attribute(action, attribute)
        shared = {}
        for function in functions.values():
            group = _shared_reservation(function, states)
            for key, other in (
                ("reservation", reservation),
                ("reservation_time", reservation_time),
                ("reservation_temperature", reservation_temperature),
            ):
                if other is None and key in group:
                    shared.setdefault(key, group)
        return cls(tuple(dict.fromkeys(water_keys)), tank, reservation, reservation_time, reservation_temperature, shared)

    def water_percent(self, states):
        keys = (*self.water_percent_keys, *(key for key, value in states.items() if (
            _normalized(key) in _HOT_WATER_PERCENT_NAMES or (
                _normalized(key) in _HOT_WATER_NAMES
                and isinstance(value, str) and value.rstrip().endswith(("%", "％"))
            )
        )))
        for key in keys:
            value = states.get(key)
            if isinstance(value, str):
                value = value.strip().removesuffix("%").removesuffix("％")
            percent = _number(value)
            if percent is not None and 0 <= percent <= 100:
                return percent
        return None
