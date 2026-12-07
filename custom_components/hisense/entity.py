"""Shared entity helpers for the Hisense integration."""

from __future__ import annotations

from typing import Any

from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import slugify

from .const import (
    DOMAIN,
    GAS_WATER_HEATER_TYPE,
    ROOM_CONTROLLER_MODEL,
    ROOM_CONTROLLER_TYPE,
    WATER_HEATER_TYPE,
)
from .coordinator import HisenseDataUpdateCoordinator
from .gas_water_heater import HiSenseGasWaterHeater
from .pyhisenseapi import (
    HiSenseAC,
    HiSenseDryer,
    HiSenseFridge,
    HiSenseRoomController,
    HiSenseWasher,
    HiSenseWaterHeater,
)


class HisenseEntity(CoordinatorEntity[HisenseDataUpdateCoordinator]):
    """Base entity with refrigerator-specific offline handling.

    Refrigerators retain cached values after cloud read failures and become
    unavailable when explicitly offline. Their connectivity, refresh, and
    timestamp entities can opt out. Other devices use coordinator availability.
    """

    _attr_has_entity_name = True

    #: Keep the entity available when the device or the cloud is unreachable.
    _attr_available_offline: bool = False

    def __init__(
        self,
        coordinator: HisenseDataUpdateCoordinator,
        unique_suffix: str,
        object_suffix: str,
        icon: str | None = None,
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        
        device_id = coordinator.client.device_id
        slugified_device_id = slugify(device_id)
        
        self._attr_unique_id = f"{unique_suffix}_{slugified_device_id}"
        self._attr_suggested_object_id = f"{object_suffix}_{slugified_device_id}"
        
        if icon:
            self._attr_icon = icon

    @property
    def client(self) -> (
        HiSenseAC | HiSenseDryer | HiSenseFridge | HiSenseGasWaterHeater
        | HiSenseRoomController | HiSenseWasher | HiSenseWaterHeater
    ):
        """Return the device API client."""
        return self.coordinator.client

    @property
    def available(self) -> bool:
        """Use the refrigerator online flag or standard coordinator availability."""
        if self.coordinator.device_type != "冰箱":
            return super().available
        if self._attr_available_offline:
            return True
        return self.status.get("online") is not False

    @property
    def status(self) -> dict[str, Any]:
        """Return the latest coordinated status."""
        return self.coordinator.data or self.client.get_status()

    @property
    def device_info(self):
        """Return Home Assistant device registry info."""
        device_type = self.coordinator.device_type
        device_name = getattr(self.client, "device_name", "")
        
        if device_type == ROOM_CONTROLLER_TYPE:
            translation_key = None
            name = device_name or ROOM_CONTROLLER_TYPE
        elif device_type == "冰箱":
            translation_key = "hisense_fridge"
            name = device_name if device_name else "Hisense Fridge"
        elif device_type == "洗衣机":
            translation_key = "hisense_washer"
            name = device_name if device_name else "Hisense Washer"
        elif device_type == "干衣机":
            translation_key = "hisense_dryer"
            name = device_name if device_name else "Hisense Dryer"
        elif device_type == GAS_WATER_HEATER_TYPE:
            translation_key = "hisense_gas_water_heater"
            name = device_name or "Hisense Gas Water Heater"
        elif device_type == WATER_HEATER_TYPE:
            translation_key = "hisense_water_heater"
            name = device_name if device_name else "Hisense Water Heater"
        else:
            translation_key = "hisense_ac"
            name = device_name if device_name else "Hisense AC"

        return {
            "identifiers": {(DOMAIN, self.client.device_id)},
            "name": name,
            "translation_key": translation_key,
            "manufacturer": "Hisense",
            "model": ROOM_CONTROLLER_MODEL if device_type == ROOM_CONTROLLER_TYPE else device_name,
            "serial_number": self.client.device_id,
        }


@callback
def async_add_water_heater_feature(coordinators, entry, async_add_entities, entity_type):
    """Register a storage-heater feature when the coordinator discovers it."""
    def track(coordinator):
        added = False

        @callback
        def add_if_supported():
            nonlocal added
            if added or not coordinator.client.supports_heater_feature(entity_type.feature):
                return
            added = True
            async_add_entities([entity_type(coordinator)])

        add_if_supported()
        if not added:
            entry.async_on_unload(coordinator.async_add_listener(add_if_supported))

    for coordinator in coordinators.values():
        if coordinator.device_type == WATER_HEATER_TYPE:
            track(coordinator)


class HisenseWaterHeaterFeatureEntity(HisenseEntity):
    """An optional control or reading from a storage heater's product profile."""

    feature: str

    def __init__(self, coordinator):
        key = f"water_heater_{self.feature}"
        super().__init__(coordinator, key, key)
        self._attr_translation_key = key

    @property
    def available(self):
        return (
            super().available
            and self.status.get("online") is not False
            and self.client.supports_heater_feature(self.feature)
        )

    @property
    def feature_value(self):
        return self.status.get(self.feature)

    async def async_set_feature(self, value):
        if not await self.client.set_heater_feature(self.feature, value):
            if self.feature in ("heating_tank", "reservation") and self.client.uses_dc60_s7_controls:
                status = self.client.get_status()
                if status.get("power_on") is not True:
                    raise HomeAssistantError(
                        translation_domain=DOMAIN, translation_key=f"{self.feature}_requires_power",
                    )
                if self.feature == "reservation" and status.get("reservation_time") is None:
                    raise HomeAssistantError(
                        translation_domain=DOMAIN, translation_key="reservation_requires_time",
                    )
            raise HomeAssistantError(f"Hisense did not accept the water heater {self.feature.replace('_', ' ')}")
        self.coordinator.async_update_from_client()
