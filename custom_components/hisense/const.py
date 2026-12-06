"""Constants for HiSense Integration."""
DOMAIN = "hisense"
ROOM_CONTROLLER_TYPE = "室温线控器"
ROOM_CONTROLLER_MODEL = "hitachiRoomTemperatureController"
WATER_HEATER_TYPE = "热水器"
WATER_HEATER_CATEGORY = "connector.device.type.waterheater"
GAS_WATER_HEATER_TYPE = "燃气热水器"
GAS_WATER_HEATER_CATEGORY = f"{WATER_HEATER_CATEGORY}.gas"
WATER_HEATER_MODES = {1: "即时加热", 2: "中温节能", 3: "水质巡航", 4: "大水量"}

# Configuration keys
CONF_USERNAME = "username"
CONF_PASSWORD = "password"


def climate_limits_signal(device_id: str) -> str:
    """Dispatcher signal when per-device climate min/max limits change."""
    return f"{DOMAIN}_climate_limits_{device_id}"


def device_suggested_object_id(device_id: str, suffix: str) -> str:
    """Suggested entity object_id segment: slugified device id + role (for new entities)."""
    from homeassistant.util import slugify

    return f"{suffix}_{slugify(device_id)}"
