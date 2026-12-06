from homeassistant.components.water_heater import (
    STATE_GAS,
    STATE_OFF,
    WaterHeaterEntity,
    WaterHeaterEntityFeature,
)
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
from homeassistant.exceptions import HomeAssistantError

from .const import DOMAIN, GAS_WATER_HEATER_TYPE, WATER_HEATER_MODES, WATER_HEATER_TYPE
from .entity import HisenseEntity
from .pyhisenseapi import HiSenseWaterHeater

MODES = WATER_HEATER_MODES
MODE_TO_ID = {name: mode_id for mode_id, name in MODES.items()}


async def async_setup_entry(hass, config_entry, async_add_entities):
    coordinators = hass.data[DOMAIN][config_entry.entry_id]
    entity_types = {
        WATER_HEATER_TYPE: HisenseWaterHeaterEntity,
        GAS_WATER_HEATER_TYPE: HisenseGasWaterHeaterEntity,
    }
    async_add_entities(
        entity_types[coordinator.device_type](coordinator)
        for coordinator in coordinators.values()
        if coordinator.device_type in entity_types
    )


class _BaseWaterHeaterEntity(HisenseEntity, WaterHeaterEntity):
    _attr_name = "Water Heater"

    if hasattr(WaterHeaterEntity, "native_temperature_unit"):
        _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    else:
        _attr_temperature_unit = UnitOfTemperature.CELSIUS

    def __init__(self, coordinator):
        super().__init__(coordinator, "water_heater", "water_heater")

    @property
    def native_current_temperature(self):
        return self.status.get("current_temperature")

    @property
    def native_target_temperature(self):
        return self.status.get("target_temperature")

    if not hasattr(WaterHeaterEntity, "native_temperature_unit"):
        current_temperature = native_current_temperature
        target_temperature = native_target_temperature

    async def async_set_temperature(self, **kwargs):
        temperature = kwargs.get(ATTR_TEMPERATURE)
        if temperature is None:
            return
        if not await self.client.set_temperature(temperature):
            raise HomeAssistantError("Failed to set Hisense water heater temperature")
        self.coordinator.async_update_from_client()

    async def async_turn_on(self, **kwargs):
        if not await self.client.turn_on():
            raise HomeAssistantError("Failed to turn on Hisense water heater")
        self.coordinator.async_update_from_client()

    async def async_turn_off(self, **kwargs):
        if not await self.client.turn_off():
            raise HomeAssistantError("Failed to turn off Hisense water heater")
        self.coordinator.async_update_from_client()


class HisenseWaterHeaterEntity(_BaseWaterHeaterEntity):
    """Storage water heater with the existing operation modes."""

    _attr_min_temp = HiSenseWaterHeater.MIN_TEMPERATURE
    _attr_max_temp = HiSenseWaterHeater.MAX_TEMPERATURE
    _attr_target_temperature_step = 1
    _attr_operation_list = [STATE_OFF, *MODES.values()]
    _attr_supported_features = (
        WaterHeaterEntityFeature.TARGET_TEMPERATURE
        | WaterHeaterEntityFeature.OPERATION_MODE
        | WaterHeaterEntityFeature.ON_OFF
    )

    @property
    def current_operation(self):
        power_on = self.status.get("power_on")
        if power_on is False:
            return STATE_OFF
        return MODES.get(self.status.get("work_mode")) if power_on else None

    async def async_set_operation_mode(self, operation_mode):
        if operation_mode == STATE_OFF:
            await self.async_turn_off()
            return
        mode_id = MODE_TO_ID.get(operation_mode)
        if mode_id is None:
            raise HomeAssistantError(f"Unsupported Hisense water heater mode: {operation_mode}")
        previous_status = self.client.get_status()
        success = await self.client.set_mode(mode_id)
        if success or self.client.get_status() != previous_status:
            self.coordinator.async_update_from_client()
        if not success:
            raise HomeAssistantError(f"Hisense did not accept water heater mode: {operation_mode}")


class HisenseGasWaterHeaterEntity(_BaseWaterHeaterEntity):
    """Expose the controls declared by this gas heater's product schema."""

    _attr_name = None

    @property
    def available(self):
        return super().available and self.status.get("online") is not False

    @property
    def supported_features(self):
        features = WaterHeaterEntityFeature(0)
        if self.client.supports_power:
            features |= WaterHeaterEntityFeature.ON_OFF
        if self.client.temperature_range:
            features |= WaterHeaterEntityFeature.TARGET_TEMPERATURE
        return features

    @property
    def current_operation(self):
        power_on = self.status.get("power_on")
        if power_on is None:
            return None
        return STATE_GAS if power_on else STATE_OFF

    @property
    def native_temperature_unit(self):
        limits = self.client.temperature_range
        if limits and limits.fahrenheit:
            return UnitOfTemperature.FAHRENHEIT
        return UnitOfTemperature.CELSIUS

    if not hasattr(WaterHeaterEntity, "native_temperature_unit"):
        temperature_unit = native_temperature_unit

    @property
    def min_temp(self):
        limits = self.client.temperature_range
        return limits.minimum if limits else super().min_temp

    @property
    def max_temp(self):
        limits = self.client.temperature_range
        return limits.maximum if limits else super().max_temp

    @property
    def target_temperature_step(self):
        limits = self.client.temperature_range
        return limits.step if limits else None
