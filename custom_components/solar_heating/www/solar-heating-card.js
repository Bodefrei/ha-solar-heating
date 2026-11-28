/* Native thermostat card with Solar Heating status indicators. */
const isSolarHeatingClimateEntity = (hass, entityId) =>
  Boolean(
    typeof entityId === "string" &&
      entityId.startsWith("climate.") &&
      hass &&
      hass.states &&
      hass.states[entityId] &&
      hass.states[entityId].attributes.solar_heating_entity === true
  );

class SolarHeatingCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = null;
    this._hass = null;
    this._thermostatCard = null;
    this._cardHelpersPromise = null;
    this._cardCreationPromise = null;
    this._build();
  }

  setConfig(config) {
    if (!config || typeof config !== "object") {
      throw new Error("Solar Heating Card: configuration must be an object.");
    }
    if (
      config.entity !== undefined &&
      config.entity !== "" &&
      (typeof config.entity !== "string" || !config.entity.startsWith("climate."))
    ) {
      throw new Error(
        "Solar Heating Card: configure entity with a climate entity ID, for example climate.solar_heating."
      );
    }
    if (config.name !== undefined && typeof config.name !== "string") {
      throw new Error("Solar Heating Card: name must be text.");
    }

    // Keep legacy size values intact for existing YAML, but the native card
    // determines the layout and the visual editor no longer exposes this option.
    this._config = { ...config };
    this._updateThermostatCard();
    this._renderStatuses();
  }

  set hass(hass) {
    this._hass = hass;
    if (this._thermostatCard) {
      this._thermostatCard.hass = hass;
    }
    this._renderStatuses();
  }

  static getConfigElement() {
    return document.createElement("solar-heating-card-editor");
  }

  static getStubConfig(hass, entities = [], entitiesFallback = []) {
    const candidates = [
      ...entities,
      ...entitiesFallback,
      ...Object.keys((hass && hass.states) || {}),
    ];
    const entity = candidates.find((entityId) =>
      isSolarHeatingClimateEntity(hass, entityId)
    );
    return entity ? { entity } : {};
  }

  getCardSize() {
    return this._thermostatCard &&
      typeof this._thermostatCard.getCardSize === "function"
      ? this._thermostatCard.getCardSize()
      : 7;
  }

  _build() {
    const style = document.createElement("style");
    style.textContent = `
      :host { display: block; min-width: 0; }
      .shell { position: relative; min-height: 300px; }
      hui-thermostat-card { display: block; min-height: 300px; height: 100%; }
      .indicators {
        position: absolute;
        z-index: 2;
        top: 28%;
        left: 50%;
        transform: translate(-50%, -50%);
        display: flex;
        align-items: center;
        justify-content: center;
        gap: 12px;
        pointer-events: none;
        white-space: nowrap;
      }
      .indicators[hidden] { display: none; }
      .indicator {
        box-sizing: border-box;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        width: 25px;
        height: 25px;
        border-radius: 50%;
        background: var(--ha-card-background, var(--card-background-color, white));
        pointer-events: auto;
      }
      .indicator[hidden] { display: none; }
      ha-icon { --mdc-icon-size: 19px; }
      .indicator ha-icon {
        box-sizing: border-box;
        display: flex !important;
        flex: 0 0 var(--mdc-icon-size);
        align-items: center;
        justify-content: center;
        width: var(--mdc-icon-size) !important;
        height: var(--mdc-icon-size) !important;
        line-height: 0 !important;
        vertical-align: middle;
      }
      .error {
        box-sizing: border-box;
        min-height: 120px;
        padding: 24px 16px;
        color: var(--secondary-text-color);
        background: var(--ha-card-background, var(--card-background-color));
        border-radius: var(--ha-card-border-radius, 12px);
        box-shadow: var(--ha-card-box-shadow, 0 2px 4px rgba(0, 0, 0, .16));
      }
      @media (max-width: 360px) {
        .shell, hui-thermostat-card { min-height: 280px; }
        .indicators { gap: 8px; }
        .indicator { width: 23px; height: 23px; }
        ha-icon { --mdc-icon-size: 17px; }
      }
      @media (prefers-reduced-motion: reduce) {
        * { scroll-behavior: auto !important; }
      }
    `;

    this._shell = document.createElement("div");
    this._shell.className = "shell";
    this._indicators = document.createElement("div");
    this._indicators.className = "indicators";
    this._presetIndicator = this._createIndicator("mdi:radiator");
    this._solarIndicator = this._createIndicator("mdi:white-balance-sunny");
    this._auxiliaryIndicator = this._createIndicator("mdi:radiator");
    this._indicators.append(
      this._presetIndicator,
      this._solarIndicator,
      this._auxiliaryIndicator
    );
    this.shadowRoot.replaceChildren(style, this._shell);
  }

  _createIndicator(iconName) {
    const indicator = document.createElement("span");
    indicator.className = "indicator";
    indicator.setAttribute("role", "img");
    const icon = document.createElement("ha-icon");
    icon.setAttribute("icon", iconName);
    icon.setAttribute("aria-hidden", "true");
    indicator.append(icon);
    return indicator;
  }

  _updateThermostatCard() {
    if (!this._config || !this._config.entity) {
      this._thermostatCard = null;
      this._shell.replaceChildren(
        this._message(SolarHeatingCard._text[this._language()].configureCard)
      );
      return;
    }

    if (this._thermostatCard) {
      this._configureThermostatCard();
      return;
    }
    if (this._cardCreationPromise) {
      return;
    }
    this._cardCreationPromise = this._createThermostatCard();
  }

  async _createThermostatCard() {
    try {
      this._cardHelpersPromise =
        this._cardHelpersPromise ||
        (window.loadCardHelpers && window.loadCardHelpers());
      if (!this._cardHelpersPromise) {
        throw new Error("Home Assistant card helpers are unavailable.");
      }

      const helpers = await this._cardHelpersPromise;
      if (!this._config || !this._config.entity) {
        return;
      }
      this._thermostatCard = helpers.createCardElement({
        type: "thermostat",
        entity: this._config.entity,
        ...(this._config.name ? { name: this._config.name } : {}),
        show_current_as_primary: false,
      });
      this._shell.replaceChildren(this._thermostatCard, this._indicators);
      this._configureThermostatCard();
    } catch (error) {
      this._thermostatCard = null;
      this._shell.replaceChildren(
        this._message(SolarHeatingCard._text[this._language()].cardError)
      );
      // Keep the frontend error visible in the console for diagnosis.
      console.error("Solar Heating Card: unable to create thermostat card.", error);
    } finally {
      this._cardCreationPromise = null;
    }
  }

  _configureThermostatCard() {
    if (!this._thermostatCard || !this._config || !this._config.entity) {
      return;
    }
    this._thermostatCard.setConfig({
      type: "thermostat",
      entity: this._config.entity,
      ...(this._config.name ? { name: this._config.name } : {}),
      show_current_as_primary: false,
    });
    this._thermostatCard.hass = this._hass;
    this._renderStatuses();
  }

  _message(message) {
    const element = document.createElement("div");
    element.className = "error";
    element.textContent = message;
    return element;
  }

  _renderStatuses() {
    if (!this._config || !this._config.entity || !this._hass) {
      this._indicators.hidden = true;
      return;
    }

    const state = this._hass.states[this._config.entity];
    if (!state) {
      this._indicators.hidden = true;
      return;
    }

    const attributes = state.attributes || {};
    const text = SolarHeatingCard._text[this._language()];
    const preset = text.presets[attributes.preset_mode];
    this._presetIndicator.hidden = !preset;
    if (preset) {
      this._presetIndicator.querySelector("ha-icon").setAttribute("icon", preset.icon);
      this._setIndicator(this._presetIndicator, preset.color, preset.label);
    }
    const solarConfigured = attributes.solar_availability_configured === true;
    const solarAvailable = solarConfigured && attributes.solar_available === true;
    const auxiliaryConfigured = attributes.auxiliary_heating_configured === true;
    const auxiliaryActive = attributes.auxiliary_heating_active === true;
    const deltaOverride =
      auxiliaryActive &&
      attributes.temperature_difference_override_active === true;
    const overheatLockout = attributes.overheat_lockout_active === true;
    this._auxiliaryIndicator
      .querySelector("ha-icon")
      .setAttribute(
        "icon",
        overheatLockout ? "mdi:thermometer-alert" : "mdi:radiator"
      );

    this._setIndicator(
      this._solarIndicator,
      solarAvailable
        ? "var(--warning-color, #f9a825)"
        : "var(--disabled-text-color, var(--secondary-text-color))",
      `${text.solar}: ${
        !solarConfigured
          ? text.notConfigured
          : solarAvailable
            ? text.available
            : text.notAvailable
      }`
    );
    const auxiliaryColor = overheatLockout
      ? "var(--warning-color, #f9a825)"
      : !auxiliaryActive
        ? "var(--disabled-text-color, var(--secondary-text-color))"
        : deltaOverride
          ? "var(--error-color, #db4437)"
          : "var(--warning-color, #f9a825)";
    const auxiliaryLabel = overheatLockout
      ? text.overheatLockout
      : `${text.auxiliary}: ${
          !auxiliaryConfigured
            ? text.noAuxiliary
            : !auxiliaryActive
              ? text.inactive
              : deltaOverride
                ? text.activeDelta
                : text.active
        }`;
    this._setIndicator(
      this._auxiliaryIndicator,
      auxiliaryColor,
      auxiliaryLabel
    );
    this._indicators.hidden = false;
  }

  _setIndicator(indicator, color, label) {
    indicator.style.color = color;
    indicator.setAttribute("aria-label", label);
    indicator.setAttribute("title", label);
  }

  _language() {
    const language =
      (this._hass &&
        ((this._hass.locale && this._hass.locale.language) || this._hass.language)) ||
      navigator.language ||
      "en";
    return language.toLowerCase().startsWith("de") ? "de" : "en";
  }

  static get _text() {
    return {
      en: {
        presets: {
          radiators_only: {
            icon: "mdi:radiator",
            color: "var(--disabled-text-color, var(--secondary-text-color))",
            label: "Heating mode: Radiators only",
          },
          solar_assisted: {
            icon: "mdi:white-balance-sunny",
            color: "var(--success-color, #43a047)",
            label: "Heating mode: Solar assisted",
          },
          all_heaters: {
            icon: "mdi:fire",
            color: "var(--info-color, #1e88e5)",
            label: "Heating mode: All heaters",
          },
        },
        solar: "Solar availability",
        available: "Available",
        notAvailable: "Not available",
        notConfigured: "Not configured",
        auxiliary: "Auxiliary heating",
        active: "Active",
        activeDelta: "Active because of the temperature-difference override",
        inactive: "Inactive",
        overheatLockout: "Overheat protection lockout active",
        noAuxiliary: "No auxiliary heaters configured",
        configureCard: "Choose a climate entity in the card editor.",
        cardError: "The Home Assistant thermostat card could not be loaded.",
        tileError: "The Home Assistant tile card could not be loaded.",
      },
      de: {
        presets: {
          radiators_only: {
            icon: "mdi:radiator",
            color: "var(--disabled-text-color, var(--secondary-text-color))",
            label: "Heizmodus: Nur Heizkörper",
          },
          solar_assisted: {
            icon: "mdi:white-balance-sunny",
            color: "var(--success-color, #43a047)",
            label: "Heizmodus: Solarunterstützt",
          },
          all_heaters: {
            icon: "mdi:fire",
            color: "var(--info-color, #1e88e5)",
            label: "Heizmodus: Alle Heizgeräte",
          },
        },
        solar: "Solarverfügbarkeit",
        available: "Verfügbar",
        notAvailable: "Nicht verfügbar",
        notConfigured: "Nicht konfiguriert",
        auxiliary: "Zusatzheizung",
        active: "Aktiv",
        activeDelta: "Aktiv durch die Temperaturunterschieds-Übersteuerung",
        inactive: "Inaktiv",
        overheatLockout: "Überhitzungsschutz-Sperre aktiv",
        noAuxiliary: "Keine Zusatzheizer konfiguriert",
        configureCard: "Wähle im Karteneditor eine Klima-Entität aus.",
        cardError: "Die Home-Assistant-Thermostatkarte konnte nicht geladen werden.",
        tileError: "Die Home-Assistant-Kachelkarte konnte nicht geladen werden.",
      },
    };
  }

  static get _editorText() {
    return {
      en: {
        entity: "Climate entity",
        entityHelper: "Choose the combined Solar Heating climate entity.",
        name: "Name",
        nameHelper: "Optional title shown at the top of the card.",
      },
      de: {
        entity: "Klima-Entität",
        entityHelper: "Wähle die kombinierte Solar-Heating-Klima-Entität aus.",
        name: "Name",
        nameHelper: "Optionaler Titel am oberen Rand der Karte.",
      },
    };
  }
}

customElements.define("solar-heating-card", SolarHeatingCard);

class SolarHeatingCardEditor extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = {};
    this._hass = null;
    this._language = null;
  }

  connectedCallback() {
    this._form = document.createElement("ha-form");
    this._form.addEventListener("value-changed", (event) => {
      const config = { ...this._config, ...event.detail.value };
      if (!config.name) {
        delete config.name;
      }
      this._config = config;
      this.dispatchEvent(
        new CustomEvent("config-changed", {
          detail: { config },
          bubbles: true,
          composed: true,
        })
      );
    });
    this.shadowRoot.replaceChildren(this._form);
    this._updateForm(true);
  }

  setConfig(config) {
    this._config = { ...config };
    this._updateForm(true);
  }

  set hass(hass) {
    this._hass = hass;
    this._updateForm();
  }

  _updateForm(updateData = false) {
    if (!this._form) {
      return;
    }

    this._form.hass = this._hass;
    if (updateData) {
      // Do not surface or rewrite legacy YAML `size` values in the editor.
      const formData = { ...this._config };
      delete formData.size;
      this._form.data = formData;
    }

    const language =
      (this._hass &&
        ((this._hass.locale && this._hass.locale.language) || this._hass.language)) ||
      navigator.language ||
      "en";
    const locale = language.toLowerCase().startsWith("de") ? "de" : "en";
    if (locale === this._language) {
      return;
    }
    this._language = locale;
    const text = SolarHeatingCard._editorText[locale];
    this._form.schema = [
      {
        name: "entity",
        required: true,
        selector: { entity: { filter: [{ domain: "climate" }] } },
      },
      { name: "name", selector: { text: {} } },
    ];
    this._form.computeLabel = (schema) => text[schema.name];
    this._form.computeHelper = (schema) =>
      schema.name === "entity"
        ? text.entityHelper
        : schema.name === "name"
          ? text.nameHelper
          : undefined;
  }
}

customElements.define("solar-heating-card-editor", SolarHeatingCardEditor);

class SolarHeatingTileCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = null;
    this._hass = null;
    this._tileCard = null;
    this._cardHelpersPromise = null;
    this._cardCreationPromise = null;
    this._build();
  }

  setConfig(config) {
    if (!config || typeof config !== "object") {
      throw new Error("Solar Heating Tile: configuration must be an object.");
    }
    if (
      config.entity !== undefined &&
      config.entity !== "" &&
      (typeof config.entity !== "string" || !config.entity.startsWith("climate."))
    ) {
      throw new Error(
        "Solar Heating Tile: configure entity with a climate entity ID, for example climate.solar_heating."
      );
    }
    if (config.name !== undefined && typeof config.name !== "string") {
      throw new Error("Solar Heating Tile: name must be text.");
    }

    this._config = { ...config };
    this._updateTileCard();
    this._renderStatuses();
  }

  set hass(hass) {
    this._hass = hass;
    if (this._tileCard) {
      this._tileCard.hass = hass;
    }
    this._renderStatuses();
  }

  static getConfigElement() {
    return document.createElement("solar-heating-card-editor");
  }

  static getStubConfig(hass, entities = [], entitiesFallback = []) {
    const candidates = [
      ...entities,
      ...entitiesFallback,
      ...Object.keys((hass && hass.states) || {}),
    ];
    const entity = candidates.find((entityId) =>
      isSolarHeatingClimateEntity(hass, entityId)
    );
    return entity ? { entity } : {};
  }

  getCardSize() {
    return this._tileCard &&
      typeof this._tileCard.getCardSize === "function"
      ? this._tileCard.getCardSize()
      : 3;
  }

  _build() {
    const style = document.createElement("style");
    style.textContent = `
      :host { display: block; min-width: 0; }
      .shell { position: relative; min-width: 0; }
      hui-tile-card {
        display: block;
        min-width: 0;
        --solar-heating-status-reserve: 104px;
      }
      .indicators {
        position: absolute;
        z-index: 2;
        top: 14px;
        right: 14px;
        display: flex;
        flex-direction: row;
        align-items: center;
        gap: 5px;
        pointer-events: none;
      }
      .indicators[hidden] { display: none; }
      .indicator {
        box-sizing: border-box;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        width: 26px;
        height: 26px;
        border-radius: 50%;
        background: var(--ha-card-background, var(--card-background-color, white));
        pointer-events: auto;
      }
      .indicator[hidden] { display: none; }
      ha-icon { --mdc-icon-size: 18px; }
      .indicator ha-icon {
        box-sizing: border-box;
        display: flex !important;
        flex: 0 0 var(--mdc-icon-size);
        align-items: center;
        justify-content: center;
        width: var(--mdc-icon-size) !important;
        height: var(--mdc-icon-size) !important;
        line-height: 0 !important;
        vertical-align: middle;
      }
      .error {
        box-sizing: border-box;
        min-height: 100px;
        padding: 20px 16px;
        color: var(--secondary-text-color);
        background: var(--ha-card-background, var(--card-background-color));
        border-radius: var(--ha-card-border-radius, 12px);
        box-shadow: var(--ha-card-box-shadow, 0 2px 4px rgba(0, 0, 0, .16));
      }
      @media (max-width: 360px) {
        hui-tile-card { --solar-heating-status-reserve: 88px; }
        .indicators { top: 11px; right: 10px; gap: 3px; }
        .indicator { width: 23px; height: 23px; }
        ha-icon { --mdc-icon-size: 16px; }
      }
    `;

    this._shell = document.createElement("div");
    this._shell.className = "shell";
    this._indicators = document.createElement("div");
    this._indicators.className = "indicators";
    this._presetIndicator = this._createIndicator("mdi:radiator");
    this._solarIndicator = this._createIndicator("mdi:white-balance-sunny");
    this._auxiliaryIndicator = this._createIndicator("mdi:radiator");
    this._indicators.append(
      this._presetIndicator,
      this._solarIndicator,
      this._auxiliaryIndicator
    );
    this.shadowRoot.replaceChildren(style, this._shell);
  }

  _createIndicator(iconName) {
    const indicator = document.createElement("span");
    indicator.className = "indicator";
    indicator.setAttribute("role", "img");
    const icon = document.createElement("ha-icon");
    icon.setAttribute("icon", iconName);
    icon.setAttribute("aria-hidden", "true");
    indicator.append(icon);
    return indicator;
  }

  _updateTileCard() {
    if (!this._config || !this._config.entity) {
      this._tileCard = null;
      this._shell.replaceChildren(
        this._message(SolarHeatingCard._text[this._language()].configureCard)
      );
      return;
    }

    if (this._tileCard) {
      this._configureTileCard();
      return;
    }
    if (this._cardCreationPromise) {
      return;
    }
    this._cardCreationPromise = this._createTileCard();
  }

  async _createTileCard() {
    try {
      this._cardHelpersPromise =
        this._cardHelpersPromise ||
        (window.loadCardHelpers && window.loadCardHelpers());
      if (!this._cardHelpersPromise) {
        throw new Error("Home Assistant card helpers are unavailable.");
      }

      const helpers = await this._cardHelpersPromise;
      if (!this._config || !this._config.entity) {
        return;
      }
      this._tileCard = helpers.createCardElement(this._nativeTileConfig());
      this._shell.replaceChildren(this._tileCard, this._indicators);
      this._configureTileCard();
    } catch (error) {
      this._tileCard = null;
      this._shell.replaceChildren(
        this._message(SolarHeatingCard._text[this._language()].tileError)
      );
      console.error("Solar Heating Tile: unable to create native tile card.", error);
    } finally {
      this._cardCreationPromise = null;
    }
  }

  _nativeTileConfig() {
    return {
      type: "tile",
      entity: this._config.entity,
      ...(this._config.name ? { name: this._config.name } : {}),
      features: [{ type: "target-temperature", style: "buttons" }],
      features_position: "bottom",
    };
  }

  _configureTileCard() {
    if (!this._tileCard || !this._config || !this._config.entity) {
      return;
    }
    this._tileCard.setConfig(this._nativeTileConfig());
    this._reserveStatusSpace();
    this._tileCard.hass = this._hass;
    this._renderStatuses();
  }

  _reserveStatusSpace() {
    const root = this._tileCard.shadowRoot;
    if (!root || root.querySelector("style[data-solar-heating-status-space]")) {
      return;
    }

    const style = document.createElement("style");
    style.setAttribute("data-solar-heating-status-space", "");
    // Keep a dedicated strip in the native tile header for the status icons.
    style.textContent = `
      ha-tile-info {
        width: calc(100% - var(--solar-heating-status-reserve, 68px)) !important;
      }
    `;
    root.append(style);
  }

  _message(message) {
    const element = document.createElement("div");
    element.className = "error";
    element.textContent = message;
    return element;
  }

  _renderStatuses() {
    if (!this._config || !this._config.entity || !this._hass) {
      this._indicators.hidden = true;
      return;
    }

    const state = this._hass.states[this._config.entity];
    if (!state) {
      this._indicators.hidden = true;
      return;
    }

    const attributes = state.attributes || {};
    const text = SolarHeatingCard._text[this._language()];
    const preset = text.presets[attributes.preset_mode];
    this._presetIndicator.hidden = !preset;
    if (preset) {
      this._presetIndicator.querySelector("ha-icon").setAttribute("icon", preset.icon);
      this._setIndicator(this._presetIndicator, preset.color, preset.label);
    }
    const solarConfigured = attributes.solar_availability_configured === true;
    const solarAvailable = solarConfigured && attributes.solar_available === true;
    const auxiliaryConfigured = attributes.auxiliary_heating_configured === true;
    const auxiliaryActive = attributes.auxiliary_heating_active === true;
    const deltaOverride =
      auxiliaryActive &&
      attributes.temperature_difference_override_active === true;
    const overheatLockout = attributes.overheat_lockout_active === true;
    this._auxiliaryIndicator
      .querySelector("ha-icon")
      .setAttribute(
        "icon",
        overheatLockout ? "mdi:thermometer-alert" : "mdi:radiator"
      );

    this._setIndicator(
      this._solarIndicator,
      solarAvailable
        ? "var(--warning-color, #f9a825)"
        : "var(--disabled-text-color, var(--secondary-text-color))",
      `${text.solar}: ${
        !solarConfigured
          ? text.notConfigured
          : solarAvailable
            ? text.available
            : text.notAvailable
      }`
    );
    const auxiliaryColor = overheatLockout
      ? "var(--warning-color, #f9a825)"
      : !auxiliaryActive
        ? "var(--disabled-text-color, var(--secondary-text-color))"
        : deltaOverride
          ? "var(--error-color, #db4437)"
          : "var(--warning-color, #f9a825)";
    const auxiliaryLabel = overheatLockout
      ? text.overheatLockout
      : `${text.auxiliary}: ${
          !auxiliaryConfigured
            ? text.noAuxiliary
            : !auxiliaryActive
              ? text.inactive
              : deltaOverride
                ? text.activeDelta
                : text.active
        }`;
    this._setIndicator(
      this._auxiliaryIndicator,
      auxiliaryColor,
      auxiliaryLabel
    );
    this._indicators.hidden = false;
  }

  _setIndicator(indicator, color, label) {
    indicator.style.color = color;
    indicator.setAttribute("aria-label", label);
    indicator.setAttribute("title", label);
  }

  _language() {
    const language =
      (this._hass &&
        ((this._hass.locale && this._hass.locale.language) || this._hass.language)) ||
      navigator.language ||
      "en";
    return language.toLowerCase().startsWith("de") ? "de" : "en";
  }
}

customElements.define("solar-heating-tile", SolarHeatingTileCard);

window.customCards = window.customCards || [];
window.customCards.push({
  type: "solar-heating-card",
  name: "Solar Heating Thermostat",
  description: "Native thermostat controls with Solar Heating status indicators.",
  getEntitySuggestion: (hass, entityId) =>
    isSolarHeatingClimateEntity(hass, entityId)
      ? {
          config: {
            type: "custom:solar-heating-card",
            entity: entityId,
          },
        }
      : undefined,
});
window.customCards.push({
  type: "solar-heating-tile",
  name: "Solar Heating Tile",
  description: "Compact native tile controls with Solar Heating status indicators.",
  getConfigElement: () => document.createElement("solar-heating-card-editor"),
  getStubConfig: SolarHeatingTileCard.getStubConfig,
  getEntitySuggestion: (hass, entityId) =>
    isSolarHeatingClimateEntity(hass, entityId)
      ? {
          config: {
            type: "custom:solar-heating-tile",
            entity: entityId,
          },
        }
      : undefined,
});
