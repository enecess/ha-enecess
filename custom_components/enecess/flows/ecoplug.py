"""Set up ecoPlug accounts and edit the selected plugs."""

from typing import Any

from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import SelectSelectorMode
import voluptuous as vol

from ..clients.cloud import EnecessApi, EnecessApiError, EnecessAuthError
from ..const import (
    CONF_CLOUD_BASE_URL,
    CONST_ADD_MODE,
    CONST_ADD_MODE_CLOUD,
    CONST_CLOUD_PASSWORD,
    CONST_CLOUD_TOKEN,
    CONST_CLOUD_USERNAME,
    CONST_DEVICE_ECOPLUG,
    CONST_DEVICE_TYPE,
    CONST_ECOPLUG_DEVICES,
    CONST_ECOPLUG_SELECTED,
)
from ..ecoplug.model import build_plug_options, select_plugs
from .navigation import navigable_step


class EcoPlugSetupMixin:
    """Create a cloud entry for the selected plugs."""

    def _show_ecoplug_cloud_login_form(
        self, errors: dict[str, str] | None = None
    ) -> FlowResult:
        return self.async_show_form(  # type: ignore[return-value]
            step_id="ecoplug_cloud_login",
            data_schema=vol.Schema(
                {
                    vol.Required(CONST_CLOUD_USERNAME): str,
                    vol.Required(CONST_CLOUD_PASSWORD): str,
                }
            ),
            errors=errors or {},
        )

    @navigable_step
    async def async_step_ecoplug_cloud_login(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Authenticate the cloud account and discover ecoPlug devices."""
        if user_input is None:
            return self._show_ecoplug_cloud_login_form()

        username = str(user_input[CONST_CLOUD_USERNAME])
        password = str(user_input[CONST_CLOUD_PASSWORD])
        api = self._get_cloud_api()
        try:
            token = await api.generate_token(username, password)
            devices = await api.get_hardware_list(token, hardware_type=2)
        except EnecessAuthError:
            return self._show_ecoplug_cloud_login_form({"base": "auth_failed"})
        except (EnecessApiError, OSError, TimeoutError, ValueError):
            return self._show_ecoplug_cloud_login_form({"base": "cannot_connect"})

        if not build_plug_options(devices):
            return self._show_ecoplug_cloud_login_form({"base": "no_devices_found"})

        self._cloud_username = username
        self._cloud_password = password
        self._cloud_token = token
        self._ecoplug_devices = devices
        return await self.async_step_ecoplug_select()  # type: ignore[return-value]

    @navigable_step
    async def async_step_ecoplug_select(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Choose which cloud ecoPlug devices belong to the entry."""
        options = build_plug_options(self._ecoplug_devices)
        if user_input is None:
            return self._show_ecoplug_select_form(options)

        selected = user_input.get(CONST_ECOPLUG_SELECTED) or []
        if options and not selected:
            return self._show_ecoplug_select_form(
                options, errors={"base": "no_devices_selected"}
            )
        devices = select_plugs(self._ecoplug_devices, selected)
        if not devices:
            return self._show_ecoplug_select_form(
                options,
                errors={"base": "no_devices_found"},
            )

        assert self._cloud_username is not None
        assert self._cloud_password is not None
        assert self._cloud_token is not None
        unique_username = self._cloud_username.strip().casefold()
        existing_entry = await self.async_set_unique_id(
            f"ecoplug:{unique_username}:mode_cloud"
        )
        if existing_entry is not None:
            return self.async_abort(reason="already_configured")  # type: ignore[return-value]

        return self.async_create_entry(
            title=f"ecoPlug ({self._cloud_username})",
            data={
                CONST_DEVICE_TYPE: CONST_DEVICE_ECOPLUG,
                CONST_ADD_MODE: CONST_ADD_MODE_CLOUD,
                CONST_CLOUD_USERNAME: self._cloud_username,
                CONST_CLOUD_PASSWORD: self._cloud_password,
                CONST_CLOUD_TOKEN: self._cloud_token,
                CONST_ECOPLUG_DEVICES: devices,
            },
            options={},
        )

    def _show_ecoplug_select_form(
        self,
        options: dict[str, str],
        errors: dict[str, str] | None = None,
    ) -> FlowResult:
        return self.async_show_form(  # type: ignore[return-value]
            step_id="ecoplug_select",
            data_schema=vol.Schema(
                {
                    vol.Optional(CONST_ECOPLUG_SELECTED): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=[
                                {"value": serial, "label": label}
                                for serial, label in options.items()
                            ],
                            multiple=True,
                            mode=SelectSelectorMode.LIST,
                        )
                    )
                }
            ),
            errors=errors or {},
        )


class EcoPlugOptionsMixin:
    """Choose plugs for an existing account."""

    @navigable_step
    async def async_step_ecoplug_select(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Choose which cloud ecoPlug devices belong to the entry."""
        if user_input is None or not self._ecoplug_devices:
            errors = await self._async_refresh_ecoplug_devices()
            return self._show_ecoplug_select_form(errors=errors)

        selected = user_input.get(CONST_ECOPLUG_SELECTED) or []
        devices = select_plugs(self._ecoplug_devices, selected)
        if not devices:
            return self._show_ecoplug_select_form(
                errors={"base": "no_devices_selected"},
            )

        return self._finish_ecoplug_options(devices)

    async def _async_refresh_ecoplug_devices(self) -> dict[str, str] | None:
        session = async_get_clientsession(self.hass)
        api = EnecessApi(session=session, base_url=CONF_CLOUD_BASE_URL)
        try:
            token = await api.generate_token(
                self._entry.data[CONST_CLOUD_USERNAME],
                self._entry.data[CONST_CLOUD_PASSWORD],
            )
            devices = await api.get_hardware_list(token, hardware_type=2)
        except EnecessAuthError:
            self._ecoplug_devices = []
            return {"base": "auth_failed"}
        except (EnecessApiError, OSError, TimeoutError, ValueError):
            self._ecoplug_devices = []
            return {"base": "cannot_connect"}

        if not build_plug_options(devices):
            self._ecoplug_devices = []
            return {"base": "no_devices_found"}

        self._cloud_token = token
        # Discovery may omit a saved plug. Keep it selectable, preferring live names.
        self._ecoplug_devices = [
            *devices,
            *self._entry.data.get(CONST_ECOPLUG_DEVICES, []),
        ]
        return None

    def _show_ecoplug_select_form(
        self, errors: dict[str, str] | None = None
    ) -> FlowResult:
        options = build_plug_options(self._ecoplug_devices)
        if not options:
            return self.async_show_form(
                step_id="ecoplug_select",
                data_schema=vol.Schema({}),
                errors=errors or {},
            )
        current = build_plug_options(self._entry.data.get(CONST_ECOPLUG_DEVICES, []))
        default = [serial for serial in options if serial in current]
        return self.async_show_form(
            step_id="ecoplug_select",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONST_ECOPLUG_SELECTED,
                        default=default,
                    ): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=[
                                {"value": serial, "label": label}
                                for serial, label in options.items()
                            ],
                            multiple=True,
                            mode=SelectSelectorMode.LIST,
                        )
                    )
                }
            ),
            errors=errors or {},
        )
