"""Authenticate ecoMain accounts and discover cloud masters and children."""

from typing import Any

from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import SelectSelectorMode
import voluptuous as vol

from ...clients.cloud import EnecessApi, EnecessApiError, EnecessAuthError, ecosub_index
from ...const import (
    CONF_CLOUD_BASE_URL,
    CONST_ADD_MODE,
    CONST_ADD_MODE_CLOUD,
    CONST_CLOUD_PASSWORD,
    CONST_CLOUD_TOKEN,
    CONST_CLOUD_USERNAME,
    CONST_DEVICE_ECOMAIN,
    CONST_DEVICE_TYPE,
)
from ...ecomain.const import (
    CONF_ECOMAIN_AVAILABLE_SLAVES,
    CONST_ECOMAIN_CLOUD_MASTER,
    CONST_ECOMAIN_CLOUD_MASTER_ID,
    CONST_ECOMAIN_CLOUD_SLAVE_MAP,
    CONST_ECOMAIN_CLOUD_SLAVES,
    CONST_ECOMAIN_MASTERS,
    CONST_ECOMAIN_SELECTED_SLAVES,
    CONST_ECOMAIN_SERIAL,
)
from ...ecomain.extras.model import selection_removes_extra_sources
from ..navigation import navigable_step


class CloudSetupMixin:
    """Select an ecoMain master and its cloud children."""

    @navigable_step
    async def async_step_ecomain_cloud_login(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Authenticate the cloud account and discover ecoMain devices."""
        if user_input is None:
            return self.async_show_form(  # type: ignore[return-value]
                step_id="ecomain_cloud_login",
                data_schema=vol.Schema(
                    {
                        vol.Required(CONST_CLOUD_USERNAME): str,
                        vol.Required(CONST_CLOUD_PASSWORD): str,
                    }
                ),
                errors={},
            )

        username = str(user_input[CONST_CLOUD_USERNAME]).strip()
        password = str(user_input[CONST_CLOUD_PASSWORD])

        api = self._get_cloud_api()
        try:
            token = await api.generate_token(username, password)
            masters = await api.get_hardware_list(token, hardware_type=0)
        except EnecessAuthError:
            error = "auth_failed"
        except (EnecessApiError, OSError, TimeoutError, ValueError):
            error = "cannot_connect"
        else:
            if not masters:
                error = "no_devices_found"
            else:
                self._cloud_username = username
                self._cloud_password = password
                self._cloud_token = token
                self._ecomain_cloud_config[CONST_ECOMAIN_MASTERS] = masters
                return await self.async_step_ecomain_cloud_master()  # type: ignore[return-value]
        result = await self.async_step_ecomain_cloud_login()
        result["errors"] = {"base": error}
        return result

    @navigable_step
    async def async_step_ecomain_cloud_master(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Choose the cloud master and discover its slave devices."""
        assert self._cloud_token is not None
        assert self._cloud_username is not None
        assert self._cloud_password is not None

        masters = self._ecomain_cloud_config.get(CONST_ECOMAIN_MASTERS, [])
        api = self._get_cloud_api()

        if user_input is None:
            options = {
                str(int(m["id"])): str(m.get("name") or m["hardware_number"])
                for m in masters
            }
            default_master = next(iter(options)) if options else None
            return self.async_show_form(  # type: ignore[return-value]
                step_id="ecomain_cloud_master",
                data_schema=vol.Schema(
                    {
                        vol.Required(
                            CONST_ECOMAIN_CLOUD_MASTER_ID, default=default_master
                        ): vol.In(options)
                    }
                ),
                errors={},
            )

        master_id = int(user_input[CONST_ECOMAIN_CLOUD_MASTER_ID])
        ecomain_cloud_master = next(
            (m for m in masters if int(m["id"]) == master_id), None
        )
        if ecomain_cloud_master is None:
            return self.async_abort(reason="no_devices_found")  # type: ignore[return-value]

        try:
            ecomain_cloud_slaves = await api.get_hardware_list(
                self._cloud_token,
                hardware_type=1,
                parent_id=master_id,
            )
        except EnecessAuthError:
            result = await self.async_step_ecomain_cloud_master()
            result["errors"] = {"base": "auth_failed"}
            return result
        except (EnecessApiError, OSError, TimeoutError, ValueError):
            result = await self.async_step_ecomain_cloud_master()
            result["errors"] = {"base": "cannot_connect"}
            return result
        for slave in ecomain_cloud_slaves:
            slave_index = ecosub_index(slave["hardware_number"])
            if slave_index is not None:
                slave["index"] = slave_index
        self._ecomain_cloud_config[CONST_ECOMAIN_CLOUD_MASTER] = ecomain_cloud_master
        self._ecomain_cloud_config[CONST_ECOMAIN_SERIAL] = ecomain_cloud_master[
            "hardware_number"
        ]
        self._ecomain_cloud_config[CONST_ECOMAIN_CLOUD_SLAVES] = ecomain_cloud_slaves

        return await self.async_step_ecomain_cloud_confirm()  # type: ignore[return-value]

    @navigable_step
    async def async_step_ecomain_cloud_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Confirm the selected cloud ecoMain devices."""
        if user_input is None:
            self._set_confirm_only()

            ecomain_cloud_slaves = self._ecomain_cloud_config[
                CONST_ECOMAIN_CLOUD_SLAVES
            ]
            slave_indices = [
                slave["index"] for slave in ecomain_cloud_slaves if "index" in slave
            ]
            slave_options = sorted(map(str, slave_indices))
            slave_options = [
                s for s in slave_options if s in CONF_ECOMAIN_AVAILABLE_SLAVES
            ]

            return self.async_show_form(  # type: ignore[return-value]
                step_id="ecomain_cloud_confirm",
                data_schema=vol.Schema(
                    {
                        vol.Optional(
                            CONST_ECOMAIN_SELECTED_SLAVES, default=slave_options
                        ): selector.SelectSelector(
                            selector.SelectSelectorConfig(
                                options=slave_options,
                                multiple=True,
                                translation_key=CONST_ECOMAIN_SELECTED_SLAVES,
                                mode=SelectSelectorMode.LIST,
                            )
                        )
                    }
                    if slave_options
                    else {}
                ),
                description_placeholders={
                    CONST_ECOMAIN_SERIAL: self._ecomain_cloud_config.get(
                        CONST_ECOMAIN_SERIAL
                    ),
                },
            )
        options = self._options_data()
        submitted_slaves = user_input.get(CONST_ECOMAIN_SELECTED_SLAVES, [])
        selected_slaves = self._normalize_slaves(submitted_slaves)
        proposed = {**options, CONST_ECOMAIN_SELECTED_SLAVES: selected_slaves}
        if selection_removes_extra_sources(self._entry_data, options, proposed):
            result = await self.async_step_ecomain_cloud_confirm()
            result["errors"] = {"base": "slave_in_use"}
            return result
        assert self._cloud_username is not None
        assert self._cloud_password is not None
        assert self._cloud_token is not None

        cloud_master = self._ecomain_cloud_config.get(CONST_ECOMAIN_CLOUD_MASTER)
        assert cloud_master is not None
        serial = cloud_master["hardware_number"]

        cloud_slaves = self._ecomain_cloud_config.get(CONST_ECOMAIN_CLOUD_SLAVES)

        slave_map = {}
        for index in map(int, submitted_slaves):
            slave = next(
                (s for s in cloud_slaves if s.get("index") == index),
                {},
            )
            if slave:
                slave_map[index] = slave["hardware_number"]

        if self._entry_by_unique_id(f"ecomain:{serial}:mode_cloud") is not None:
            return self.async_abort(reason="already_configured")  # type: ignore[return-value]

        self._entry_data = {
            CONST_DEVICE_TYPE: CONST_DEVICE_ECOMAIN,
            CONST_ADD_MODE: CONST_ADD_MODE_CLOUD,
            CONST_CLOUD_USERNAME: self._cloud_username,
            CONST_CLOUD_PASSWORD: self._cloud_password,
            CONST_CLOUD_TOKEN: self._cloud_token,
            CONST_ECOMAIN_SERIAL: serial,
            CONST_ECOMAIN_SELECTED_SLAVES: selected_slaves,
            CONST_ECOMAIN_CLOUD_SLAVE_MAP: slave_map,
        }
        return await self.async_step_measurement_types()


class CloudOptionsMixin:
    """Refresh cloud devices while retaining selected offline children."""

    async def _async_refresh_cloud_slaves(self) -> dict[str, str] | None:
        session = async_get_clientsession(self.hass)
        api = EnecessApi(session=session, base_url=CONF_CLOUD_BASE_URL)
        try:
            token = await api.generate_token(
                self._entry.data[CONST_CLOUD_USERNAME],
                self._entry.data[CONST_CLOUD_PASSWORD],
            )
            masters = await api.get_hardware_list(token, hardware_type=0)
            serial = str(self._entry.data[CONST_ECOMAIN_SERIAL])
            master = next((m for m in masters if m["hardware_number"] == serial), None)
            if master is None:
                self._available_slaves = []
                return {"base": "no_devices_found"}
            cloud_slaves = await api.get_hardware_list(
                token, hardware_type=1, parent_id=int(master["id"])
            )
        except EnecessAuthError:
            self._available_slaves = []
            return {"base": "auth_failed"}
        except (EnecessApiError, OSError, TimeoutError, ValueError):
            self._available_slaves = []
            return {"base": "cannot_connect"}

        allowed = set(CONF_ECOMAIN_AVAILABLE_SLAVES)
        self._cloud_token = token
        self._available_slaves = []
        # A missing discovery result must not erase a selected device's identity.
        for slave in cloud_slaves:
            slave_index = ecosub_index(slave["hardware_number"])
            if slave_index is not None and str(slave_index) in allowed:
                self._available_slaves.append(str(slave_index))
                self._cloud_slave_map[slave_index] = slave["hardware_number"]
        self._available_slaves = sorted(set(self._available_slaves), key=int)
        return None

    def _normalize_slave_map(self, slave_map: dict[int | str, str]) -> dict[int, str]:
        normalized = {}
        for idx, hardware_number in (slave_map or {}).items():
            try:
                normalized[int(idx)] = hardware_number
            except (TypeError, ValueError):
                continue
        return normalized
