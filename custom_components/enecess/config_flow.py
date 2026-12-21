"""Register enecess setup, route products, and renew cloud credentials."""

from typing import Any

from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import SelectSelectorMode
import voluptuous as vol

from .clients.cloud import EnecessApi, EnecessApiError, EnecessAuthError
from .const import (
    CONF_CLOUD_BASE_URL,
    CONST_ADD_MODE,
    CONST_ADD_MODE_CLOUD,
    CONST_ADD_MODE_LOCAL,
    CONST_CLOUD_PASSWORD,
    CONST_CLOUD_TOKEN,
    CONST_CLOUD_USERNAME,
    CONST_DEVICE_ECOMAIN,
    CONST_DEVICE_ECOPLUG,
    CONST_DEVICE_TYPE,
    DEVICE_CONFIGS,
    DOMAIN,
)
from .ecomain.const import CONST_ECOMAIN_SERIAL
from .flows import options
from .flows.ecomain import local
from .flows.ecomain.cloud import CloudSetupMixin
from .flows.ecomain.extras import ExtraEntityFlowMixin
from .flows.ecomain.formula import FormulaFlowMixin
from .flows.ecomain.measurements import MeasurementFlowMixin
from .flows.ecomain.menu import EcoMainSetupMenuMixin
from .flows.ecoplug import EcoPlugSetupMixin
from .flows.navigation import FlowNavigationMixin, navigable_step


class ConfigFlow(
    FlowNavigationMixin,
    EcoMainSetupMenuMixin,
    local.LocalSetupMixin,
    CloudSetupMixin,
    EcoPlugSetupMixin,
    MeasurementFlowMixin,
    ExtraEntityFlowMixin,
    FormulaFlowMixin,
    config_entries.ConfigFlow,
    domain=DOMAIN,
):
    """Configure local and cloud devices while preserving navigation drafts."""

    VERSION = 1
    _is_options_flow = False

    def __init__(self) -> None:
        """Initialize the flow state and configuration drafts."""
        self._discovered: list[local.DiscoveredDevice] = []
        self._device_type: str | None = None
        self._mode: str | None = None
        self._cloud_api: EnecessApi | None = None
        self._cloud_token: str | None = None
        self._cloud_username: str | None = None
        self._cloud_password: str | None = None
        self._ecomain_local_config: dict[str, Any] = {}
        self._ecomain_cloud_config: dict[str, Any] = {}
        self._ecoplug_devices: list[dict[str, Any]] = []
        self._entry_data: dict[str, Any] = {}
        self._extra_entities: list[dict[str, Any]] = []
        self._measurement_types: list[str] | None = None
        self._solar_measurement_types: list[str] | None = None
        self._navigation_initial_state = self._navigation_snapshot()

    @staticmethod
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        """Create the options flow for an existing config entry."""
        return options.EnecessOptionsFlow(config_entry)

    @navigable_step
    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Select the device family to configure."""
        if user_input is None:
            return self.async_show_form(  # type: ignore[return-value]
                step_id="user",
                data_schema=vol.Schema(
                    {
                        vol.Required(CONST_DEVICE_TYPE): selector.SelectSelector(
                            selector.SelectSelectorConfig(
                                options=list(DEVICE_CONFIGS.keys()),
                                translation_key=CONST_DEVICE_TYPE,
                                mode=SelectSelectorMode.LIST,
                            )
                        )
                    }
                ),
            )

        device_type = user_input[CONST_DEVICE_TYPE]
        self._device_type = device_type
        if device_type == CONST_DEVICE_ECOMAIN:
            return await self.async_step_ecomain_mode()  # type: ignore[return-value]
        if device_type == CONST_DEVICE_ECOPLUG:
            self._mode = CONST_ADD_MODE_CLOUD
            return await self.async_step_ecoplug_cloud_login()  # type: ignore[return-value]

        return self.async_abort(reason="unsupported_device_type")  # type: ignore[return-value]

    async def async_step_reauth(self, entry_data: dict[str, Any]) -> FlowResult:
        """Renew credentials for the existing cloud account."""
        return await self.async_step_reauth_confirm()

    @navigable_step
    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Validate replacement credentials for the original cloud account."""
        entry = self._get_reauth_entry()
        errors = {}
        if user_input is not None:
            username = user_input.get(CONST_CLOUD_USERNAME, "").strip()
            password = user_input.get(CONST_CLOUD_PASSWORD, "")
            if not username or not password.strip():
                errors["base"] = "invalid_input"
            elif username != entry.data[CONST_CLOUD_USERNAME].strip():
                errors["base"] = "account_mismatch"
            else:
                session = async_get_clientsession(self.hass)
                api = EnecessApi(session, CONF_CLOUD_BASE_URL)
                try:
                    token = await api.generate_token(username, password)
                except EnecessAuthError:
                    errors["base"] = "auth_failed"
                except (EnecessApiError, OSError, TimeoutError, ValueError):
                    errors["base"] = "cannot_connect"
                else:
                    return self.async_update_reload_and_abort(
                        entry,
                        data_updates={
                            CONST_CLOUD_USERNAME: username,
                            CONST_CLOUD_PASSWORD: password,
                            CONST_CLOUD_TOKEN: token,
                        },
                    )
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONST_CLOUD_USERNAME, default=entry.data[CONST_CLOUD_USERNAME]
                    ): str,
                    vol.Required(CONST_CLOUD_PASSWORD): str,
                }
            ),
            errors=errors,
        )

    def _get_cloud_api(self) -> EnecessApi:
        if self._cloud_api is None:
            session = async_get_clientsession(self.hass)
            self._cloud_api = EnecessApi(session=session, base_url=CONF_CLOUD_BASE_URL)
        return self._cloud_api

    async def _create_config_entry(self) -> FlowResult:
        serial = self._entry_data.get(CONST_ECOMAIN_SERIAL)
        mode = self._entry_data.get(CONST_ADD_MODE)
        mode_key = (
            CONST_ADD_MODE_CLOUD
            if mode == CONST_ADD_MODE_CLOUD
            else CONST_ADD_MODE_LOCAL
        )
        existing_entry = await self.async_set_unique_id(
            f"ecomain:{serial}:mode_{mode_key}",
            raise_on_progress=False,
        )
        if existing_entry is not None:
            return self.async_abort(reason="already_configured")  # type: ignore[return-value]

        return self.async_create_entry(
            title=self._build_title(),
            data=self._entry_data,
            options=self._options_data(),
        )

    def _build_title(self) -> str:
        ecomain_serial = self._ecomain_local_config.get(
            CONST_ECOMAIN_SERIAL
        ) or self._ecomain_cloud_config.get(CONST_ECOMAIN_SERIAL)
        mode_key = (
            CONST_ADD_MODE_CLOUD
            if self._mode == CONST_ADD_MODE_CLOUD
            else CONST_ADD_MODE_LOCAL
        )
        return f"ecoMain {ecomain_serial} ({mode_key.title()})"

    def _entry_by_unique_id(self, unique_id: str):
        return next(
            (
                entry
                for entry in self._async_current_entries()
                if entry.unique_id == unique_id
            ),
            None,
        )
