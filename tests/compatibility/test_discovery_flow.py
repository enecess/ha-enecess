"""Exercise discovery identity and cancellation with the real HA flow manager."""

import asyncio
from ipaddress import ip_address
from string import Formatter
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from homeassistant.config_entries import SOURCE_IGNORE
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo
from homeassistant.helpers.translation import async_get_translations
from test_runtime import RealHARuntimeFixture

from custom_components.enecess import const as c
from custom_components.enecess.config_flow import ConfigFlow
from custom_components.enecess.ecomain import const as ecomain
from custom_components.enecess.flows.ecomain import local


class DiscoveryFlowTests(RealHARuntimeFixture):
    """Keep discovery cards identifiable while users reset configuration drafts."""

    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.register_integration()
        context = patch(
            "homeassistant.config_entries._async_get_flow_handler",
            AsyncMock(return_value=ConfigFlow),
        )
        context.start()
        self.addCleanup(context.stop)
        # Entry registration remains real; setting up network platforms is out of scope.
        context = patch.object(
            self.hass.config_entries, "async_setup", AsyncMock(return_value=True)
        )
        context.start()
        self.addCleanup(context.stop)

    async def asyncTearDown(self):
        for flow in self.hass.config_entries.flow.async_progress():
            self.hass.config_entries.flow.async_abort(flow["flow_id"])
        await super().asyncTearDown()

    async def discover(self, host="192.0.2.10", serial="FICTIONAL-DISCOVERY-001"):
        config = c.DEVICE_CONFIGS[c.CONST_DEVICE_ECOMAIN].discovery
        address = ip_address(host)
        return await self.hass.config_entries.flow.async_init(
            c.DOMAIN,
            context={"source": "zeroconf"},
            data=ZeroconfServiceInfo(
                ip_address=address,
                ip_addresses=[address],
                port=80,
                type=config.mdns_type,
                name=f"{config.mdns_prefix}{serial}.{config.mdns_type}",
                hostname="fictional-discovery.local.",
                properties={},
            ),
        )

    async def test_discovery_titles_identify_devices_without_loaded_translations(self):
        first = await self.discover()
        second = await self.discover("192.0.2.11", "FICTIONAL-DISCOVERY-002")
        progress = {
            item["flow_id"]: item
            for item in self.hass.config_entries.flow.async_progress()
        }
        for result, expected in (
            (first, "ecoMain FICTIONAL-DISCOVERY-001"),
            (second, "ecoMain FICTIONAL-DISCOVERY-002"),
        ):
            with self.subTest(title=expected):
                # HA uses name when config.flow_title has not been loaded yet.
                placeholders = progress[result["flow_id"]]["context"][
                    "title_placeholders"
                ]
                self.assertEqual(placeholders.get("name"), expected)

    async def test_automatic_reauth_titles_resolve_for_both_products(self):
        for kind, title in (("cloud", "My ecoMain"), ("plug", "My ecoPlug")):
            entry = self.make_entry(kind)
            self.hass.config_entries.async_update_entry(entry, title=title)
            entry.async_start_reauth(self.hass)
            await self.hass.async_block_till_done()
            progress = next(entry.async_get_active_flows(self.hass, {"reauth"}))
            for language in ("en", "de", "fr", "it", "pl", "zh-Hans"):
                with self.subTest(kind=kind, language=language):
                    translations = await async_get_translations(
                        self.hass, language, "config", {c.DOMAIN}
                    )
                    template = translations["component.enecess.config.flow_title"]
                    placeholders = progress["context"]["title_placeholders"]
                    required = {
                        field for _, field, _, _ in Formatter().parse(template) if field
                    }
                    self.assertLessEqual(required, placeholders.keys())
                    self.assertEqual(template.format_map(placeholders), title)

    async def test_automatic_reauth_fields_have_localized_labels(self):
        for kind in ("cloud", "plug"):
            entry = self.make_entry(kind)
            entry.async_start_reauth(self.hass)
            await self.hass.async_block_till_done()
            progress = next(entry.async_get_active_flows(self.hass, {"reauth"}))
            result = await self.hass.config_entries.flow.async_configure(
                progress["flow_id"]
            )
            self.assertEqual(result["step_id"], "reauth_confirm")
            fields = {str(field) for field in result["data_schema"].schema}
            self.assertEqual(fields, {"username", "password", "flow_action"})
            for language in ("en", "de", "fr", "it", "pl", "zh-Hans"):
                translations = await async_get_translations(
                    self.hass, language, "config", {c.DOMAIN}
                )
                for field in fields:
                    with self.subTest(kind=kind, language=language, field=field):
                        key = (
                            f"component.enecess.config.step.reauth_confirm.data.{field}"
                        )
                        self.assertTrue(translations.get(key))

    async def test_loaded_discovery_titles_resolve_in_every_locale(self):
        result = await self.discover()
        progress = self.hass.config_entries.flow.async_progress()[0]
        for language in ("en", "de", "fr", "it", "pl", "zh-Hans"):
            with self.subTest(language=language):
                translations = await async_get_translations(
                    self.hass, language, "config", {c.DOMAIN}
                )
                template = translations["component.enecess.config.flow_title"]
                self.assertEqual(
                    template.format_map(progress["context"]["title_placeholders"]),
                    "ecoMain FICTIONAL-DISCOVERY-001",
                )
        self.assertEqual(result["step_id"], "ecomain_local_confirm")

    async def test_repeated_discovery_keeps_only_original_pending_card(self):
        first = await self.discover()
        second = await self.discover("192.0.2.11")
        self.assertEqual(second["type"], "abort")
        self.assertEqual(second["reason"], "already_in_progress")
        progress = self.hass.config_entries.flow.async_progress()
        self.assertEqual([item["flow_id"] for item in progress], [first["flow_id"]])

    async def test_cancel_retains_identity_card_and_original_device(self):
        result = await self.discover()
        flow_id = result["flow_id"]
        manager = self.hass.config_entries.flow
        result = await manager.async_configure(flow_id, {})
        self.assertEqual(result["step_id"], "ecomain_local_setup")
        self.assertNotIn("ecomain_selected_slaves", result["data_schema"]({}))
        result = await manager.async_configure(
            flow_id, {"local_update_interval": "30"}
        )
        self.assertEqual(result["step_id"], "measurement_types_local")
        result = await manager.async_configure(
            flow_id, {"measurement_types": ["voltage"], "flow_action": "save"}
        )
        result = await manager.async_configure(flow_id, {"extra_action": "cancel"})
        self.assertEqual(result["flow_id"], flow_id)
        self.assertEqual(result["step_id"], "ecomain_local_confirm")
        self.assertEqual(result["data_schema"]({}), {})
        self.assertEqual(
            result["description_placeholders"]["ecomain_host"], "192.0.2.10"
        )
        progress = manager.async_progress()
        self.assertEqual(len(progress), 1)
        self.assertEqual(
            progress[0]["context"]["title_placeholders"].get("name"),
            "ecoMain FICTIONAL-DISCOVERY-001",
        )
        self.assertEqual(
            progress[0]["context"].get("unique_id"),
            "ecomain:FICTIONAL-DISCOVERY-001:mode_local",
        )
        self.assertEqual(self.hass.config_entries.async_entries(c.DOMAIN), [])
        duplicate = await self.discover("192.0.2.11")
        self.assertEqual(duplicate["reason"], "already_in_progress")
        restarted = await manager.async_configure(flow_id, {})
        self.assertEqual(restarted["step_id"], "ecomain_local_setup")
        self.assertEqual(
            restarted["data_schema"]({})["local_update_interval"], "5"
        )
        restarted = await manager.async_configure(flow_id, {})
        self.assertEqual(restarted["step_id"], "measurement_types_local")
        defaults = restarted["data_schema"]({})["measurement_types"]
        self.assertNotEqual(defaults, ["voltage"])

    async def test_discovery_card_can_be_ignored_and_stays_ignored(self):
        result = await self.discover()
        manager = self.hass.config_entries.flow
        progress = manager.async_progress()[0]
        unique_id = progress["context"].get("unique_id")
        self.assertEqual(unique_id, "ecomain:FICTIONAL-DISCOVERY-001:mode_local")
        ignored = await manager.async_init(
            c.DOMAIN,
            context={"source": SOURCE_IGNORE},
            data={"unique_id": unique_id, "title": "Fictional discovered meter"},
        )
        self.assertEqual(ignored["type"], "create_entry")
        self.assertFalse(
            any(p["flow_id"] == result["flow_id"] for p in manager.async_progress())
        )
        repeated = await self.discover("192.0.2.11")
        self.assertEqual(repeated["reason"], "already_configured")
        self.assertEqual(len(self.hass.config_entries.async_entries(c.DOMAIN)), 1)

    async def test_discovery_updates_auto_host_but_preserves_manual_host(self):
        for mode in (c.CONST_ADD_MODE_LOCAL_AUTO, c.CONST_ADD_MODE_LOCAL_MANUAL):
            with self.subTest(mode=mode):
                entry = self.make_entry("local")
                self.hass.config_entries.async_update_entry(
                    entry,
                    unique_id="ecomain:FICTIONAL-DISCOVERY-001:mode_local",
                    data={**entry.data, c.CONST_ADD_MODE: mode},
                )
                result = await self.discover()
                self.assertEqual(result["reason"], "already_configured")
                self.assertEqual(entry.data[c.CONST_MDNS_IP], "192.0.2.10")
                self.assertEqual(
                    entry.data[ecomain.CONST_ECOMAIN_HOST],
                    "192.0.2.10"
                    if mode == c.CONST_ADD_MODE_LOCAL_AUTO
                    else "192.0.2.1",
                )
                self.hass.config_entries._entries.pop(entry.entry_id)

    async def test_cancelled_scan_releases_shared_zeroconf_browser(self):
        flow = ConfigFlow()
        flow.hass = self.hass
        started = asyncio.Event()
        browser = SimpleNamespace(async_cancel=AsyncMock())

        def start_browser(*args, **kwargs):
            started.set()
            return browser

        with (
            patch.object(
                local.zeroconf,
                "async_get_async_instance",
                AsyncMock(return_value=SimpleNamespace(zeroconf=object())),
            ),
            patch.object(local, "AsyncServiceBrowser", side_effect=start_browser),
        ):
            task = asyncio.create_task(
                flow._async_mdns_scan(c.DEVICE_CONFIGS["ecomain"].discovery)
            )
            await started.wait()
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
        browser.async_cancel.assert_awaited_once()
