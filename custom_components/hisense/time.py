"""Storage water heater reservation time."""

from homeassistant.components.time import TimeEntity

from .const import DOMAIN
from .entity import HisenseWaterHeaterFeatureEntity, async_add_water_heater_feature


async def async_setup_entry(hass, config_entry, async_add_entities):
    coordinators = hass.data[DOMAIN][config_entry.entry_id]
    async_add_water_heater_feature(coordinators, config_entry, async_add_entities, HisenseReservationTime)


class HisenseReservationTime(HisenseWaterHeaterFeatureEntity, TimeEntity):
    feature = "reservation_time"
    _attr_icon = "mdi:clock-outline"

    @property
    def native_value(self):
        return self.feature_value

    async def async_set_value(self, value):
        await self.async_set_feature(value)
