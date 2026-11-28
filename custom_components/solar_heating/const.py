"""Constants for the Solar Heating integration."""

DOMAIN = "solar_heating"
PLATFORMS = ["climate"]

CONF_NAME = "name"
CONF_CLIMATE_ENTITIES = "climate_entities"
CONF_AUXILIARY_SWITCHES = "auxiliary_switches"
CONF_SOLAR_ENTITY = "solar_entity"
CONF_SOLAR_THRESHOLD = "solar_threshold"
CONF_SOLAR_THRESHOLD_ON = "solar_threshold_on"
CONF_SOLAR_THRESHOLD_OFF = "solar_threshold_off"
CONF_SOLAR_THRESHOLD_BELOW = "solar_threshold_below"
CONF_TEMPERATURE_DIFFERENCE = "temperature_difference"
CONF_OVERHEAT_PROTECTION = "overheat_protection"

PRESET_RADIATORS_ONLY = "radiators_only"
PRESET_SOLAR_ASSISTED = "solar_assisted"
PRESET_ALL_HEATERS = "all_heaters"
PRESETS = [
    PRESET_RADIATORS_ONLY,
    PRESET_SOLAR_ASSISTED,
    PRESET_ALL_HEATERS,
]
