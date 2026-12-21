"""Discover and validate local ecoMain devices during setup and refresh."""

import asyncio
from dataclasses import dataclass
from typing import Any

from homeassistant.components import zeroconf
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import selector
from homeassistant.helpers.selector import SelectSelectorMode
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo
import voluptuous as vol
from zeroconf import ServiceStateChange
from zeroconf.asyncio import AsyncServiceBrowser, AsyncServiceInfo

from ...clients.modbus import EnecessModbusClient
from ...const import (
    CONF_ECOMAIN_PORT,
    CONF_LOCAL_MDNS_SCAN_INTERVAL,
    CONF_LOCAL_UPDATE_INTERVAL,
    CONST_ADD_MODE,
    CONST_ADD_MODE_LOCAL_AUTO,
    CONST_DEVICE_ECOMAIN,
    CONST_DEVICE_TYPE,
    CONST_LOCAL_UPDATE_INTERVAL,
    CONST_MDNS_IP,
    DEVICE_CONFIGS,
    DiscoveryConfig,
)
from ...ecomain.access.local.validation import (
    LocalValidationResult,
    async_validate_local_device,
)
from ...ecomain.const import (
    CONF_ECOMAIN_AVAILABLE_SLAVES,
    CONF_ECOMAIN_FIRMWARE_READ_TIMEOUT,
    CONF_ECOMAIN_FIRMWARE_VERSION_REGISTER,
    CONF_ECOMAIN_MIN_FIRMWARE_VERSION,
    CONF_ECOMAIN_SLAVE_ONLINE_REGISTER_COUNT,
    CONF_ECOMAIN_SLAVE_ONLINE_REGISTER_START,
    CONF_ECOMAIN_SOLAR_DEVICE_INDEX,
    CONST_ECOMAIN_FIRMWARE_VERSION,
    CONST_ECOMAIN_HOST,
    CONST_ECOMAIN_ONLINE_SLAVES,
    CONST_ECOMAIN_PORT,
    CONST_ECOMAIN_SELECTED_SLAVES,
    CONST_ECOMAIN_SERIAL,
)
from ...ecomain.extras.model import selection_removes_extra_sources
from ..navigation import navigable_step
from .menu import modbus_polling_fields


@dataclass(frozen=True)
class DiscoveredDevice:
    """Describe a local device found through multicast discovery."""

    serial: str
    hostname: str
    service_name: str
    ip: str | None


async def _async_probe_local_device(host: str, port: int) -> LocalValidationResult:
    client = EnecessModbusClient(host, port)
    return await async_validate_local_device(
        client,
        firmware_register=CONF_ECOMAIN_FIRMWARE_VERSION_REGISTER,
        minimum_firmware=CONF_ECOMAIN_MIN_FIRMWARE_VERSION,
        slave_register_start=CONF_ECOMAIN_SLAVE_ONLINE_REGISTER_START,
        slave_register_count=CONF_ECOMAIN_SLAVE_ONLINE_REGISTER_COUNT,
        allowed_slaves={
            *CONF_ECOMAIN_AVAILABLE_SLAVES,
            str(CONF_ECOMAIN_SOLAR_DEVICE_INDEX),
        },
        firmware_timeout=CONF_ECOMAIN_FIRMWARE_READ_TIMEOUT,
    )


class LocalSetupMixin:
    """Handle local discovery, confirmation, and initial child selection."""

    async def _async_mdns_scan(
        self, discovery_config: DiscoveryConfig
    ) -> list[DiscoveredDevice]:
        zc_inst = await zeroconf.async_get_async_instance(self.hass)
        found_names: set[str] = set()

        mdns_type = discovery_config.mdns_type
        mdns_prefix = discovery_config.mdns_prefix

        def _on_service_state_change(
            zeroconf,
            service_type: str,
            name: str,
            state_change: ServiceStateChange,
            **kwargs,
        ) -> None:
            if (
                state_change is ServiceStateChange.Added
                and service_type == mdns_type
                and name.startswith(mdns_prefix)
            ):
                found_names.add(name)

        browser = AsyncServiceBrowser(
            zc_inst.zeroconf,
            mdns_type,
            handlers=[_on_service_state_change],
        )

        try:
            await asyncio.sleep(CONF_LOCAL_MDNS_SCAN_INTERVAL)
        finally:
            await browser.async_cancel()

        results: list[DiscoveredDevice] = []

        for name in sorted(found_names):
            # name format like: "{mdns_prefix}XXXX._http._tcp.local."
            instance = name.split(".", 1)[0]
            serial = instance[len(mdns_prefix) :]
            if not serial:
                continue

            info = AsyncServiceInfo(mdns_type, name)
            ok = await info.async_request(zc_inst.zeroconf, timeout=2000)
            if not ok or not info.server:
                continue

            hostname = info.server.rstrip(".")
            ip: str | None = None
            addrs = info.parsed_addresses()
            if addrs:
                ip = next((addr for addr in addrs if "." in addr), addrs[0])

            results.append(
                DiscoveredDevice(
                    serial=serial,
                    hostname=hostname,
                    service_name=name,
                    ip=ip,
                )
            )

        return results

    @navigable_step
    async def async_step_ecomain_auto_scan(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Discover local ecoMain devices and select a serial number."""
        discovery_config = DEVICE_CONFIGS[CONST_DEVICE_ECOMAIN].discovery
        if discovery_config is None:
            return self.async_abort(reason="auto_discovery_not_supported")  # type: ignore[return-value]

        if user_input is None or CONST_ECOMAIN_SERIAL not in user_input:
            self._discovered = await self._async_mdns_scan(discovery_config)
            if not self._discovered:
                return self.async_show_form(  # type: ignore[return-value]
                    step_id="ecomain_auto_scan",
                    data_schema=vol.Schema({}),
                    errors={"base": "no_devices_found"},
                    description_placeholders={},
                )

            options = {
                d.serial: f"ecoMain {d.serial} ({d.ip})" for d in self._discovered
            }
            return self.async_show_form(  # type: ignore[return-value]
                step_id="ecomain_auto_scan",
                data_schema=vol.Schema(
                    {
                        vol.Required(CONST_ECOMAIN_SERIAL): selector.SelectSelector(
                            selector.SelectSelectorConfig(
                                options=[
                                    {"value": serial, "label": label}
                                    for serial, label in options.items()
                                ],
                                mode=SelectSelectorMode.DROPDOWN,
                            )
                        )
                    }
                ),
                errors={},
            )

        selected_serial = user_input[CONST_ECOMAIN_SERIAL]
        selected = next(
            (d for d in self._discovered if d.serial == selected_serial), None
        )

        if selected is None:
            return self.async_abort(reason="no_devices_found")  # type: ignore[return-value]

        self._ecomain_local_config = {
            CONST_ECOMAIN_SERIAL: selected.serial,
            CONST_MDNS_IP: selected.ip,
        }

        return await self.async_step_ecomain_local_confirm()  # type: ignore[return-value]

    @navigable_step
    async def async_step_ecomain_manual(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Validate a manually entered local ecoMain address."""
        if user_input is None:
            return self.async_show_form(  # type: ignore[return-value]
                step_id="ecomain_manual",
                data_schema=vol.Schema(
                    {
                        vol.Required(CONST_ECOMAIN_SERIAL): str,
                        vol.Required(CONST_ECOMAIN_HOST): str,
                    }
                ),
                errors={},
            )

        host = user_input[CONST_ECOMAIN_HOST].strip()
        serial = user_input[CONST_ECOMAIN_SERIAL].strip()

        if not host or not serial:
            return self.async_show_form(  # type: ignore[return-value]
                step_id="ecomain_manual",
                data_schema=vol.Schema(
                    {
                        vol.Required(CONST_ECOMAIN_SERIAL): str,
                        vol.Required(CONST_ECOMAIN_HOST): str,
                    }
                ),
                errors={"base": "invalid_input"},
            )

        self._ecomain_local_config = {
            CONST_ECOMAIN_SERIAL: serial,
            CONST_ECOMAIN_HOST: host,
        }

        return await self.async_step_ecomain_local_confirm()  # type: ignore[return-value]

    @staticmethod
    def _extract_serial_from_service_name(
        service_name: str,
        mdns_prefix: str,
    ) -> str | None:
        instance = service_name.partition(".")[0]
        if not instance.startswith(mdns_prefix):
            return None
        serial = instance[len(mdns_prefix) :]
        return serial or None

    def _match_discovery(
        self,
        discovery_info: ZeroconfServiceInfo,
    ) -> tuple[str, DiscoveredDevice] | None:
        svc_type = discovery_info.type
        svc_name = discovery_info.name

        for device_type, config in DEVICE_CONFIGS.items():
            discovery = config.discovery
            if (
                not discovery
                or svc_type != discovery.mdns_type
                or not svc_name.startswith(discovery.mdns_prefix)
            ):
                continue

            serial = self._extract_serial_from_service_name(
                svc_name, discovery.mdns_prefix
            )
            if serial is None:
                continue

            hostname = discovery_info.hostname or discovery_info.host or ""
            hostname = hostname.rstrip(".") if hostname else ""

            device = DiscoveredDevice(
                serial=serial,
                hostname=hostname,
                service_name=svc_name,
                ip=discovery_info.host,
            )
            return device_type, device
        return None

    async def async_step_zeroconf(
        self, discovery_info: ZeroconfServiceInfo
    ) -> FlowResult:
        """Handle an announced device and update its discovered address."""
        match = self._match_discovery(discovery_info)
        if match is None:
            return self.async_abort(reason="no_matching_discovery")  # type: ignore[return-value]

        self._device_type, selected = match
        self._mode = CONST_ADD_MODE_LOCAL_AUTO
        self._ecomain_local_config = {
            CONST_ECOMAIN_SERIAL: selected.serial,
            CONST_MDNS_IP: selected.ip,
        }

        self.context["title_placeholders"] = {
            "name": f"ecoMain {selected.serial}",
            CONST_ECOMAIN_SERIAL: selected.serial,
            CONST_ECOMAIN_HOST: selected.ip,
        }

        unique_id = f"ecomain:{selected.serial}:mode_local"
        existing_entry = await self.async_set_unique_id(unique_id)
        updates = None
        if existing_entry is not None:
            updates = {CONST_MDNS_IP: selected.ip}
            if existing_entry.data.get(CONST_ADD_MODE) == CONST_ADD_MODE_LOCAL_AUTO:
                updates[CONST_ECOMAIN_HOST] = selected.ip
        self._abort_if_unique_id_configured(updates=updates, reload_on_update=False)

        self._navigation_discovery_state = self._navigation_snapshot()
        return await self.async_step_ecomain_local_confirm()  # type: ignore[return-value]

    async def _async_validate_local_device(
        self, host: str, port: int
    ) -> dict[str, str] | None:
        result = await _async_probe_local_device(host, port)
        if result.error is not None:
            return {"base": result.error}
        self._ecomain_local_config[CONST_ECOMAIN_ONLINE_SLAVES] = (
            result.online_slaves or []
        )
        self._ecomain_local_config[CONST_ECOMAIN_FIRMWARE_VERSION] = (
            result.firmware_version
        )
        return None

    @navigable_step
    async def async_step_ecomain_local_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Confirm the identity of a discovered local device."""
        if user_input is None:
            self._set_confirm_only()
            return self.async_show_form(  # type: ignore[return-value]
                step_id="ecomain_local_confirm",
                data_schema=vol.Schema({}),
                description_placeholders={
                    CONST_ECOMAIN_SERIAL: self._ecomain_local_config.get(
                        CONST_ECOMAIN_SERIAL
                    ),
                    CONST_ECOMAIN_HOST: self._ecomain_local_config.get(CONST_MDNS_IP)
                    or self._ecomain_local_config.get(CONST_ECOMAIN_HOST),
                },
            )
        return await self.async_step_ecomain_local_setup()  # type: ignore[return-value]

    @navigable_step
    async def async_step_ecomain_local_setup(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Choose the local polling interval and any online child devices."""
        local_config = self._ecomain_local_config
        host = local_config.get(CONST_MDNS_IP) or local_config.get(CONST_ECOMAIN_HOST)
        ecomain_serial = local_config.get(CONST_ECOMAIN_SERIAL)
        errors = None

        if CONST_ECOMAIN_ONLINE_SLAVES not in local_config:
            errors = await self._async_validate_local_device(host, CONF_ECOMAIN_PORT)
        elif user_input is not None:
            selected = self._normalize_slaves(
                user_input.get(CONST_ECOMAIN_SELECTED_SLAVES)
            )
            options = self._options_data()
            proposed = {**options, CONST_ECOMAIN_SELECTED_SLAVES: selected}
            if selection_removes_extra_sources(self._entry_data, options, proposed):
                errors = {"base": "slave_in_use"}
            elif (
                self._entry_by_unique_id(f"ecomain:{ecomain_serial}:mode_local")
                is not None
            ):
                return self.async_abort(reason="already_configured")  # type: ignore[return-value]
            else:
                if CONST_LOCAL_UPDATE_INTERVAL in user_input:
                    local_config[CONST_LOCAL_UPDATE_INTERVAL] = int(
                        user_input[CONST_LOCAL_UPDATE_INTERVAL]
                    )
                self._entry_data = {
                    CONST_DEVICE_TYPE: CONST_DEVICE_ECOMAIN,
                    CONST_ADD_MODE: self._mode,
                    CONST_ECOMAIN_HOST: host,
                    CONST_ECOMAIN_PORT: CONF_ECOMAIN_PORT,
                    CONST_ECOMAIN_SERIAL: ecomain_serial,
                    CONST_ECOMAIN_FIRMWARE_VERSION: local_config.get(
                        CONST_ECOMAIN_FIRMWARE_VERSION
                    ),
                    CONST_ECOMAIN_SELECTED_SLAVES: selected,
                }
                return await self.async_step_measurement_types()

        schema_fields = {}
        if CONST_ECOMAIN_ONLINE_SLAVES in local_config:
            if online_slaves := local_config[CONST_ECOMAIN_ONLINE_SLAVES]:
                schema_fields[
                    vol.Optional(CONST_ECOMAIN_SELECTED_SLAVES, default=online_slaves)
                ] = selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=online_slaves,
                        multiple=True,
                        translation_key=CONST_ECOMAIN_SELECTED_SLAVES,
                        mode=SelectSelectorMode.LIST,
                    )
                )
            schema_fields.update(
                modbus_polling_fields(
                    local_config.get(
                        CONST_LOCAL_UPDATE_INTERVAL, CONF_LOCAL_UPDATE_INTERVAL
                    )
                )
            )

        return self.async_show_form(  # type: ignore[return-value]
            step_id="ecomain_local_setup",
            data_schema=vol.Schema(schema_fields),
            errors=errors or {},
            description_placeholders={
                CONST_ECOMAIN_SERIAL: ecomain_serial,
                CONST_ECOMAIN_HOST: host,
            },
        )


class LocalOptionsMixin:
    """Refresh local capabilities for the current target."""

    @property
    def _local_target(self) -> tuple[str | None, int]:
        return (
            self._entry.data.get(CONST_ECOMAIN_HOST),
            self._entry.data.get(CONST_ECOMAIN_PORT, CONF_ECOMAIN_PORT),
        )

    async def _async_refresh_local_slaves(self) -> dict[str, str] | None:
        target = self._local_target
        if self._firmware_target != target:
            self._firmware_version = None
        self._firmware_target = target
        host, port = target
        if not host:
            self._firmware_version = None
            self._available_slaves = []
            return {"base": "cannot_connect_local"}

        result = await _async_probe_local_device(host, port)
        if result.firmware_version is not None:
            self._firmware_version = result.firmware_version
        self._available_slaves = result.online_slaves or []
        return {"base": result.error} if result.error is not None else None
