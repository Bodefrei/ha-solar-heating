"""Config flow for Solar Heating."""

from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import UnitOfTemperature
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.util import slugify

from .const import (
    CONF_AUXILIARY_SWITCHES,
    CONF_CLIMATE_ENTITIES,
    CONF_NAME,
    CONF_SOLAR_ENTITY,
    CONF_SOLAR_THRESHOLD,
    CONF_TEMPERATURE_DIFFERENCE,
    DOMAIN,
)


class SolarHeatingConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Set up a group of heating entities."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Collect the entities and heating options."""
        errors: dict[str, str] = {}

        if user_input is not None:
            if not user_input[CONF_NAME].strip():
                errors[CONF_NAME] = "name_required"
            climate_entities = user_input[CONF_CLIMATE_ENTITIES]
            errors.update(_validate_thermostats(self.hass, climate_entities))

            solar_entity = user_input.get(CONF_SOLAR_ENTITY)
            if solar_entity and solar_entity.split(".", 1)[0] == "sensor":
                threshold = user_input.get(CONF_SOLAR_THRESHOLD)
                if threshold is None or threshold < 0:
                    errors[CONF_SOLAR_THRESHOLD] = "solar_threshold_required"

            if not errors:
                await self.async_set_unique_id(slugify(user_input[CONF_NAME]))
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=user_input[CONF_NAME],
                    data=user_input,
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_NAME, default="Solar Heating"): selector.TextSelector(),
                vol.Required(CONF_CLIMATE_ENTITIES): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="climate", multiple=True)
                ),
                vol.Optional(CONF_AUXILIARY_SWITCHES): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="switch", multiple=True)
                ),
                vol.Optional(CONF_SOLAR_ENTITY): selector.EntitySelector(
                    selector.EntitySelectorConfig(
                        domain=["binary_sensor", "input_boolean", "sensor"]
                    )
                ),
                vol.Optional(CONF_SOLAR_THRESHOLD): selector.NumberSelector(
                    selector.NumberSelectorConfig(min=0, step=0.1, mode="box")
                ),
                vol.Optional(CONF_TEMPERATURE_DIFFERENCE): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=0.1,
                        step=0.1,
                        mode="box",
                        unit_of_measurement=UnitOfTemperature.CELSIUS,
                    )
                ),
            }
        )
        return self.async_show_form(
            step_id="user",
            data_schema=schema,
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: config_entries.ConfigEntry):
        """Create the options flow."""
        return SolarHeatingOptionsFlow(config_entry)


class SolarHeatingOptionsFlow(config_entries.OptionsFlow):
    """Edit the selected entities and heating options."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        """Initialize the options flow."""
        self.config_entry = config_entry
        self._data = {**config_entry.data, **config_entry.options}

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Update the configuration."""
        if user_input is not None:
            data = {**self._data, **user_input}
            errors = _validate_thermostats(self.hass, data[CONF_CLIMATE_ENTITIES])
            solar_entity = data.get(CONF_SOLAR_ENTITY)
            if solar_entity and solar_entity.split(".", 1)[0] == "sensor":
                threshold = data.get(CONF_SOLAR_THRESHOLD)
                if threshold is None or threshold < 0:
                    errors[CONF_SOLAR_THRESHOLD] = "solar_threshold_required"
            if errors:
                return self.async_show_form(
                    step_id="init",
                    data_schema=self._schema(data),
                    errors=errors,
                )
            return self.async_create_entry(title="", data=data)

        return self.async_show_form(
            step_id="init",
            data_schema=self._schema(self._data),
        )

    @staticmethod
    def _schema(data: dict[str, Any]) -> vol.Schema:
        """Build the options form with current values."""
        schema: dict[vol.Marker, Any] = {
            vol.Required(
                CONF_CLIMATE_ENTITIES,
                default=data[CONF_CLIMATE_ENTITIES],
            ): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="climate", multiple=True)
            ),
            vol.Optional(
                CONF_AUXILIARY_SWITCHES,
                default=data.get(CONF_AUXILIARY_SWITCHES, []),
            ): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="switch", multiple=True)
            ),
            vol.Optional(
                CONF_SOLAR_ENTITY,
                default=data.get(CONF_SOLAR_ENTITY),
            ): selector.EntitySelector(
                selector.EntitySelectorConfig(
                    domain=["binary_sensor", "input_boolean", "sensor"]
                )
            ),
            vol.Optional(
                CONF_SOLAR_THRESHOLD,
                default=data.get(CONF_SOLAR_THRESHOLD),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(min=0, step=0.1, mode="box")
            ),
            vol.Optional(
                CONF_TEMPERATURE_DIFFERENCE,
                default=data.get(CONF_TEMPERATURE_DIFFERENCE),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=0.1,
                    step=0.1,
                    mode="box",
                    unit_of_measurement=UnitOfTemperature.CELSIUS,
                )
            ),
        }
        return vol.Schema(schema)


def _validate_thermostats(hass, climate_entities: list[str]) -> dict[str, str]:
    """Require at least one climate entity that supports heating demand reporting."""
    if not climate_entities:
        return {CONF_CLIMATE_ENTITIES: "select_thermostat"}
    for entity_id in climate_entities:
        state = hass.states.get(entity_id)
        if (
            state is None
            or "hvac_action" not in state.attributes
            or "heat" not in (state.attributes.get("hvac_modes") or [])
        ):
            return {CONF_CLIMATE_ENTITIES: "unsupported_thermostat"}
    return {}
