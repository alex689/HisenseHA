"""AIHome gas water heater support through the product function definitions."""

import asyncio
from dataclasses import dataclass
import math

from .const import GAS_WATER_HEATER_CATEGORY
from .pyhisenseapi import (
    _DeviceFunctionAction,
    _HiSenseDevice,
    _as_known_bool,
    _as_number,
    _records,
)

_FUNCTION_PREFIX = "connector.device.function."
_POWER = _FUNCTION_PREFIX + "PowerControl"
_SET_TEMPERATURE = _FUNCTION_PREFIX + "WaterTemperatureControl"
_CURRENT_TEMPERATURE = _FUNCTION_PREFIX + "RealWaterTemperature"


def _number(value):
    number = None if isinstance(value, bool) else _as_number(value)
    return number if number is not None and math.isfinite(number) else None


@dataclass(frozen=True)
class TemperatureRange:
    minimum: float
    maximum: float
    step: float
    fahrenheit: bool

    @classmethod
    def from_attribute(cls, attribute):
        """Parse the numeric interval advertised by the product."""
        kind = str(attribute.get("type"))
        value = attribute.get("value")
        if kind not in ("1", "2") or not isinstance(value, str):
            return None
        limits = value.strip().removeprefix("[").removesuffix("]").split(",")
        if len(limits) != 2:
            return None
        minimum, maximum = map(_number, limits)
        if minimum is None or maximum is None or minimum >= maximum:
            return None
        suffix = str(attribute.get("suffix") or "").strip().upper()
        if suffix not in ("", "C", "°C", "℃", "F", "°F", "℉"):
            return None
        return cls(minimum, maximum, 1 if kind == "1" else 0.1, suffix in ("F", "°F", "℉"))


class HiSenseGasWaterHeater(_HiSenseDevice):
    """Read states and send only actions declared for this gas water heater."""

    def __init__(self, *args, product_code="", **kwargs):
        super().__init__(*args, **kwargs)
        self._product_code = product_code
        self._functions: dict[str, dict] | None = None
        self._power: _DeviceFunctionAction | None = None
        self._temperature: _DeviceFunctionAction | None = None
        self.temperature_range: TemperatureRange | None = None
        self._control_lock = asyncio.Lock()

    @property
    def supports_power(self):
        return self._power is not None

    def _attribute(self, function_code, attribute_code):
        function = (self._functions or {}).get(function_code, {})
        return next(
            (
                attribute
                for attribute in _records(function.get("attributes"))
                if attribute.get("code") == attribute_code
            ),
            {},
        )

    def _state(self, states, function_code, *fallbacks, attribute=None):
        function = (self._functions or {}).get(function_code, {})
        states_spec = _records(function.get("states"))
        for item in states_spec:
            key = item.get("code")
            if (
                isinstance(key, str) and key in states
                and (attribute is None or item.get("attribute") == attribute)
            ):
                return states[key]
        return next((states[key] for key in fallbacks if key in states), None)

    def _power_state(self, states):
        attribute_code = self._power.attribute if self._power else None
        value = self._state(states, _POWER, "powerStatus", attribute=attribute_code)
        if value is not None and attribute_code:
            attribute = self._attribute(_POWER, attribute_code)
            for option in _records(attribute.get("value")):
                if option.get("code") == value:
                    return _as_known_bool(option.get("value"))
        return _as_known_bool(value)

    async def check_status(self):
        result = await self._get_device_detail()
        if result is None:
            return None
        payload = result.get("payload") or {}
        device = payload.get("device") or {}
        states = device.get("states") or payload.get("states") or {}
        if not isinstance(states, dict):
            return None

        product = device.get("product") or {}
        product_code = str(
            product.get("code") or device.get("productCode") or self._product_code
        )
        if product_code != self._product_code:
            self._product_code = product_code
            self._functions = self._power = self._temperature = self.temperature_range = None
        if self._functions is None and self._product_code:
            self._functions = await self._get_product_functions(
                GAS_WATER_HEATER_CATEGORY, self._product_code
            )
            functions = self._functions or {}
            self._power = _DeviceFunctionAction.from_function(functions.get(_POWER, {}))
            self._temperature = _DeviceFunctionAction.from_function(
                functions.get(_SET_TEMPERATURE, {})
            )
            if self._temperature:
                self.temperature_range = TemperatureRange.from_attribute(
                    self._attribute(_SET_TEMPERATURE, self._temperature.attribute)
                )

        self.status.update({
            "online": _as_known_bool(states.get("onlineStatus", device.get("onlineStatus"))),
            "power_on": self._power_state(states),
            "current_temperature": _number(
                self._state(states, _CURRENT_TEMPERATURE, "realWaterTemperature")
            ),
            "target_temperature": _number(
                self._state(
                    states, _SET_TEMPERATURE, "setWaterTemperature", "setTemperature",
                    attribute=self._temperature.attribute if self._temperature else None,
                )
            ),
        })
        self._reconcile_pending_status(self.status.keys())
        return self.get_status()

    async def _set_power(self, enabled):
        async with self._control_lock:
            action = self._power
            if action is None or self.status.get("online") is False:
                return False
            code = "On" if enabled else "Off"
            attribute = self._attribute(_POWER, action.attribute)
            for value in _records(attribute.get("value")):
                if _as_known_bool(value.get("value")) is enabled and value.get("code"):
                    code = str(value["code"])
                    break
            if not await self._send_aihome_action(
                action.command, {action.attribute: {"code": code}},
                source_name=self.POWER_SOURCE_NAME,
            ):
                return False
            self._set_pending_status({"power_on": enabled})
            return True

    async def turn_on(self):
        return await self._set_power(True)

    async def turn_off(self):
        return await self._set_power(False)

    async def set_temperature(self, temperature):
        async with self._control_lock:
            action, limits = self._temperature, self.temperature_range
            temperature = _number(temperature)
            if (
                action is None or limits is None or temperature is None
                or self.status.get("online") is False
                or self.status.get("power_on") is not True
                or not limits.minimum <= temperature <= limits.maximum
            ):
                return False
            steps = (temperature - limits.minimum) / limits.step
            if not math.isclose(steps, round(steps), abs_tol=1e-6):
                return False
            if not await self._send_aihome_action(
                action.command, {action.attribute: {"value": temperature}},
                source_name=self.POWER_SOURCE_NAME,
            ):
                return False
            self._set_pending_status({"target_temperature": temperature})
            return True
