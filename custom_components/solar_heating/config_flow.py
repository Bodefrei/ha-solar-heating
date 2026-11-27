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
    CONF_SOLAR_THRESHOLD_BELOW,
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

            if not errors:
                await self.async_set_unique_id(slugify(user_input[CONF_NAME]))
                self._abort_if_unique_id_configured()
                self._setup_data = user_input
                if _uses_numeric_solar_sensor(user_input.get(CONF_SOLAR_ENTITY)):
                    return await self.async_step_solar_threshold()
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

    async def async_step_solar_threshold(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Collect the threshold for a numeric solar sensor."""
        errors: dict[str, str] = {}
        data = {**self._setup_data, **(user_input or {})}
        if user_input is not None:
            errors = _validate_solar_threshold(user_input)
            if not errors:
                return self.async_create_entry(
                    title=self._setup_data[CONF_NAME],
                    data=data,
                )
        return self.async_show_form(
            step_id="solar_threshold",
            data_schema=_solar_threshold_schema(data),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: config_entries.ConfigEntry):
        """Create the options flow."""
        return SolarHeatingOptionsFlow()


class SolarHeatingOptionsFlow(config_entries.OptionsFlow):
    """Edit the selected entities and heating options."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Update the configuration."""
        data = {**self.config_entry.data, **self.config_entry.options}
        if user_input is not None:
            data.update(user_input)
            errors = _validate_thermostats(self.hass, data[CONF_CLIMATE_ENTITIES])
            if errors:
                return self.async_show_form(
                    step_id="init",
                    data_schema=self._schema(data),
                    errors=errors,
                )
            if _uses_numeric_solar_sensor(data.get(CONF_SOLAR_ENTITY)):
                self._options_data = data
                return await self.async_step_solar_threshold()
            data.pop(CONF_SOLAR_THRESHOLD, None)
            data.pop(CONF_SOLAR_THRESHOLD_BELOW, None)
            return self.async_create_entry(title="", data=data)

        return self.async_show_form(
            step_id="init",
            data_schema=self._schema(data),
        )

    async def async_step_solar_threshold(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Update the threshold settings for a numeric solar sensor."""
        data = self._options_data
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = _validate_solar_threshold(user_input)
            if not errors:
                data.update(user_input)
                return self.async_create_entry(title="", data=data)
            data = {**data, **user_input}
        return self.async_show_form(
            step_id="solar_threshold",
            data_schema=_solar_threshold_schema(data),
            errors=errors,
        )

    @staticmethod
    def _schema(data: dict[str, Any]) -> vol.Schema:
        """Build the options form with current values."""
        temperature_difference = data.get(CONF_TEMPERATURE_DIFFERENCE)
        temperature_difference_field = (
            vol.Optional(
                CONF_TEMPERATURE_DIFFERENCE,
                default=temperature_difference,
            )
            if temperature_difference is not None
            else vol.Optional(CONF_TEMPERATURE_DIFFERENCE)
        )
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
            temperature_difference_field: selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=0.1,
                    step=0.1,
                    mode="box",
                    unit_of_measurement=UnitOfTemperature.CELSIUS,
                )
            ),
        }
        return vol.Schema(schema)


def _uses_numeric_solar_sensor(solar_entity: str | None) -> bool:
    """Return whether the selected solar entity needs a numeric threshold."""
    return solar_entity is not None and solar_entity.split(".", 1)[0] == "sensor"


def _solar_threshold_schema(data: dict[str, Any]) -> vol.Schema:
    """Build the threshold form shown only for numeric solar sensors."""
    threshold = data.get(CONF_SOLAR_THRESHOLD)
    threshold_field = (
        vol.Required(CONF_SOLAR_THRESHOLD, default=threshold)
        if threshold is not None
        else vol.Required(CONF_SOLAR_THRESHOLD)
    )
    return vol.Schema(
        {
            threshold_field: selector.NumberSelector(
                selector.NumberSelectorConfig(min=0, step=0.1, mode="box")
            ),
            vol.Required(
                CONF_SOLAR_THRESHOLD_BELOW,
                default=data.get(CONF_SOLAR_THRESHOLD_BELOW, False),
            ): selector.BooleanSelector(),
        }
    )


def _validate_solar_threshold(data: dict[str, Any]) -> dict[str, str]:
    """Require a non-negative threshold for numeric solar sensors."""
    threshold = data.get(CONF_SOLAR_THRESHOLD)
    if threshold is None or threshold < 0:
        return {CONF_SOLAR_THRESHOLD: "solar_threshold_required"}
    return {}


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
