"""Cloud authentication regressions using real Home Assistant contracts."""

import asyncio
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.enecess.clients.cloud import (
    EnecessApi,
    EnecessApiError,
    EnecessAuthError,
)
from custom_components.enecess.config_flow import ConfigFlow
from custom_components.enecess.ecomain.access.cloud.coordinator import (
    EcoMainCloudCoordinator,
)
from custom_components.enecess.ecoplug.coordinator import EcoPlugCloudCoordinator
from custom_components.enecess import const as c
from custom_components.enecess.ecomain import const as ecomain
import test_runtime as runtime


class CloudAuthTests(runtime.RealHARuntimeFixture):
    def meter_coordinator(self):
        entry = self.make_entry("cloud")
        self.hass.config_entries.async_update_entry(
            entry,
            data={
                **entry.data,
                ecomain.CONST_ECOMAIN_CLOUD_SLAVE_MAP: {
                    1: "FICTIONAL-SUB-1",
                    2: "FICTIONAL-SUB-2",
                },
            },
            options={ecomain.CONST_ECOMAIN_SELECTED_SLAVES: [1, 2]},
        )
        api = AsyncMock()
        coordinator = EcoMainCloudCoordinator(self.hass, entry, api)
        self.addAsyncCleanup(coordinator.async_shutdown)
        return entry, api, coordinator

    async def test_meter_auth_overrides_earlier_request_failure(self):
        entry, api, coordinator = self.meter_coordinator()

        async def request(token, serial):
            if serial == runtime.SERIAL:
                raise OSError("Fictional meter outage")
            if serial == "FICTIONAL-SUB-1" and token == "fictional-token":
                raise EnecessAuthError("expired")
            return {"ch_info": [{"ch_number": 0, "energy": 4}]}

        api.get_passageway.side_effect = request
        api.generate_token.return_value = "fictional-new-token"

        await coordinator.async_config_entry_first_refresh()

        self.assertEqual(entry.data[c.CONST_CLOUD_TOKEN], "fictional-new-token")
        self.assertEqual(coordinator.data["sub1_ch1_energy_total_1m"], 4)
        self.assertEqual(coordinator.data["sub2_ch1_energy_total_1m"], 4)
        self.assertEqual(coordinator.data["sub2_ch1_energy_accumulated"], 4)
        self.assertNotIn("main_all_energy_total_1m", coordinator.data)
        api.generate_token.assert_awaited_once()

    async def test_token_rejection_cleans_up_slow_meter_before_refresh(self):
        entry, api, coordinator = self.meter_coordinator()
        old_main_started = asyncio.Event()
        old_main_cancelled = asyncio.Event()
        refresh_saw_cleanup = []

        async def request(token, serial):
            old_token = token == "fictional-token"
            if serial == runtime.SERIAL:
                if old_token:
                    old_main_started.set()
                try:
                    await asyncio.sleep(0.27)
                except asyncio.CancelledError:
                    if old_token:
                        await asyncio.sleep(0)
                        old_main_cancelled.set()
                    raise
                raise EnecessApiError("Fictional meter outage")
            if old_token and serial == "FICTIONAL-SUB-1":
                await old_main_started.wait()
                raise EnecessAuthError("expired")
            return {"ch_info": [{"ch_number": 0, "energy": 99 if old_token else 4}]}

        async def refresh(username, password):
            refresh_saw_cleanup.append(old_main_cancelled.is_set())
            return "fictional-new-token"

        api.get_passageway.side_effect = request
        api.generate_token.side_effect = refresh
        with patch(
            "custom_components.enecess.ecomain.access.cloud.coordinator.CONF_CLOUD_UPDATE_TIMEOUT",
            0.45,
        ):
            await coordinator.async_config_entry_first_refresh()

        self.assertEqual(refresh_saw_cleanup, [True])
        self.assertEqual(entry.data[c.CONST_CLOUD_TOKEN], "fictional-new-token")
        self.assertEqual(coordinator.data["sub1_ch1_energy_accumulated"], 4)
        self.assertEqual(coordinator.data["sub2_ch1_energy_accumulated"], 4)
        self.assertNotIn("main_all_energy_total_1m", coordinator.data)

    async def test_meter_cancellation_overrides_ordinary_and_auth_errors(self):
        _, api, coordinator = self.meter_coordinator()
        api.get_passageway.side_effect = [
            EnecessApiError("Fictional meter outage"),
            EnecessAuthError("expired"),
            asyncio.CancelledError(),
        ]
        with self.assertRaises(asyncio.CancelledError):
            await coordinator._async_update_data()
        api.generate_token.assert_not_awaited()

    async def test_cancelled_poll_awaits_meter_cleanup(self):
        _, api, coordinator = self.meter_coordinator()
        pending = asyncio.Event()
        cleanup_started = asyncio.Event()
        finish_cleanup = asyncio.Event()
        cleanup_finished = asyncio.Event()
        finish_prompt = asyncio.Event()
        prompt_started = asyncio.get_running_loop().create_future()

        async def request(token, serial):
            if serial == runtime.SERIAL:
                try:
                    await pending.wait()
                finally:
                    cleanup_started.set()
                    await finish_cleanup.wait()
                    cleanup_finished.set()
            elif serial == "FICTIONAL-SUB-1":
                prompt_started.set_result(asyncio.current_task())
                try:
                    await pending.wait()
                finally:
                    await finish_prompt.wait()
            return {}

        api.get_passageway.side_effect = request
        poll = asyncio.create_task(coordinator._async_update_data())
        try:
            async with asyncio.timeout(1):
                prompt = await prompt_started
                poll.cancel()
                await cleanup_started.wait()
                # Let one cancellation complete while the other request is
                # still waiting to finish cleanup.
                finish_prompt.set()
                await asyncio.gather(prompt, return_exceptions=True)
                self.assertFalse(poll.done())
                finish_cleanup.set()
                with self.assertRaises(asyncio.CancelledError):
                    await poll
        finally:
            pending.set()
            finish_prompt.set()
            finish_cleanup.set()
            await asyncio.gather(poll, return_exceptions=True)

        self.assertTrue(cleanup_finished.is_set())
        api.generate_token.assert_not_awaited()

    async def test_unexpected_cloud_bug_is_not_disguised_as_request_failure(self):
        for cls in (EcoMainCloudCoordinator, EcoPlugCloudCoordinator):
            api = AsyncMock()
            api.get_passageway.side_effect = TypeError("fictional decoder bug")
            api.get_plug_data.side_effect = TypeError("fictional decoder bug")
            api.get_plug_state.return_value = {}
            coordinator = cls(self.hass, self.make_entry("plug"), api)
            with self.assertRaisesRegex(TypeError, "fictional decoder bug"):
                await coordinator._async_update_data()

    async def test_permanent_auth_failure_requires_reauth(self):
        with self.assertLogs(
            "custom_components.enecess.ecoplug.coordinator", level="WARNING"
        ) as logs:
            for kind, cls in (
                ("main", EcoMainCloudCoordinator),
                ("plug", EcoPlugCloudCoordinator),
            ):
                with self.subTest(kind=kind):
                    entry = self.make_entry(kind)
                    api = AsyncMock()
                    api.get_passageway.side_effect = EnecessAuthError("expired")
                    api.get_plug_data.side_effect = EnecessAuthError("expired")
                    api.get_plug_state.side_effect = EnecessAuthError("expired")
                    api.generate_token.side_effect = EnecessAuthError("bad credentials")
                    coordinator = cls(self.hass, entry, api)
                    with self.assertRaises(ConfigEntryAuthFailed):
                        await coordinator._async_update_data()
                    api.generate_token.assert_awaited_once()
                    self.assertIs(coordinator.config_entry, entry)
        self.assertEqual(
            logs.output,
            [
                "WARNING:custom_components.enecess.ecoplug.coordinator:"
                "ecoPlug account token rejected; refreshing credentials"
            ],
        )

    async def test_refresh_temporary_failure_is_update_failed(self):
        with self.assertLogs(
            "custom_components.enecess.ecoplug.coordinator", level="WARNING"
        ) as logs:
            for cls in (EcoMainCloudCoordinator, EcoPlugCloudCoordinator):
                api = AsyncMock()
                api.get_passageway.side_effect = EnecessAuthError("expired")
                api.get_plug_data.side_effect = EnecessAuthError("expired")
                api.get_plug_state.side_effect = EnecessAuthError("expired")
                api.generate_token.side_effect = EnecessApiError("temporary")
                coordinator = cls(self.hass, self.make_entry("plug"), api)
                with self.assertRaises(UpdateFailed):
                    await coordinator._async_update_data()
        self.assertEqual(
            logs.output,
            [
                "WARNING:custom_components.enecess.ecoplug.coordinator:"
                "ecoPlug account token rejected; refreshing credentials"
            ],
        )

    async def test_rejected_retry_requires_reauth_and_stops(self):
        with self.assertLogs(
            "custom_components.enecess.ecoplug.coordinator", level="WARNING"
        ) as logs:
            for cls in (EcoMainCloudCoordinator, EcoPlugCloudCoordinator):
                api = AsyncMock()
                api.get_passageway.side_effect = EnecessAuthError("expired")
                api.get_plug_data.side_effect = EnecessAuthError("expired")
                api.get_plug_state.side_effect = EnecessAuthError("expired")
                api.generate_token.return_value = "fictional-new-token"
                coordinator = cls(self.hass, self.make_entry("plug"), api)
                with self.assertRaises(ConfigEntryAuthFailed):
                    await coordinator._async_update_data()
                api.generate_token.assert_awaited_once()
                request = (
                    api.get_passageway
                    if cls is EcoMainCloudCoordinator
                    else api.get_plug_data
                )
                self.assertEqual(request.await_count, 2)
        self.assertEqual(
            logs.output,
            [
                "WARNING:custom_components.enecess.ecoplug.coordinator:"
                "ecoPlug account token rejected; refreshing credentials"
            ],
        )

    async def test_successful_refresh_updates_token_and_retries(self):
        with self.assertLogs(
            "custom_components.enecess.ecoplug.coordinator", level="WARNING"
        ) as logs:
            for cls in (EcoMainCloudCoordinator, EcoPlugCloudCoordinator):
                api = AsyncMock()
                api.get_passageway.side_effect = [EnecessAuthError("expired"), {}]
                api.get_plug_data.side_effect = [EnecessAuthError("expired"), {"data": []}]
                api.get_plug_state.return_value = {}
                api.generate_token.return_value = "fictional-refreshed-token"
                entry = self.make_entry("plug")
                coordinator = cls(self.hass, entry, api)
                await coordinator._async_update_data()
                self.assertEqual(
                    entry.data[c.CONST_CLOUD_TOKEN], "fictional-refreshed-token"
                )
                api.generate_token.assert_awaited_once()
        self.assertEqual(
            logs.output,
            [
                "WARNING:custom_components.enecess.ecoplug.coordinator:"
                "ecoPlug account token rejected; refreshing credentials"
            ],
        )

    async def test_temporary_retry_failure_is_not_auth(self):
        api = AsyncMock()
        api.get_passageway.side_effect = [
            EnecessAuthError("expired"),
            OSError("temporary"),
        ]
        api.generate_token.return_value = "fictional-refreshed-token"
        coordinator = EcoMainCloudCoordinator(self.hass, self.make_entry("main"), api)
        with self.assertRaises(UpdateFailed):
            await coordinator._async_update_data()

    async def test_reauth_failure_preserves_credentials(self):
        entry = self.make_entry("plug")
        original = dict(entry.data)
        flow = ConfigFlow()
        flow.hass = self.hass
        flow.context = {"entry_id": entry.entry_id, "source": "reauth"}
        for error, expected in (
            (EnecessAuthError("invalid"), "auth_failed"),
            (EnecessApiError("temporary"), "cannot_connect"),
        ):
            self.mocks["generate_token"].side_effect = error
            result = await flow.async_step_reauth_confirm(
                {
                    c.CONST_CLOUD_USERNAME: original[c.CONST_CLOUD_USERNAME],
                    c.CONST_CLOUD_PASSWORD: "fictional-new-password",
                }
            )
            self.assertEqual(result["errors"]["base"], expected)
            self.assertEqual(entry.data, original)

    async def test_reauth_preserves_entry_and_rejects_other_account(self):
        entry = self.make_entry("plug")
        self.hass.config_entries.async_update_entry(
            entry, options={"fictional_option": 1}
        )
        original = dict(entry.data)
        flow = ConfigFlow()
        flow.hass = self.hass
        flow.context = {"entry_id": entry.entry_id, "source": "reauth"}
        result = await flow.async_step_reauth(entry.data)
        self.assertEqual(result["step_id"], "reauth_confirm")
        result = await flow.async_step_reauth_confirm(
            {
                c.CONST_CLOUD_USERNAME: "other@example.invalid",
                c.CONST_CLOUD_PASSWORD: "fictional-new-password",
            }
        )
        self.assertEqual(result["errors"]["base"], "account_mismatch")
        with patch.object(
            self.hass.config_entries, "async_reload", new=AsyncMock(return_value=True)
        ):
            result = await flow.async_step_reauth_confirm(
                {
                    c.CONST_CLOUD_USERNAME: original[c.CONST_CLOUD_USERNAME],
                    c.CONST_CLOUD_PASSWORD: "fictional-new-password",
                }
            )
        self.assertEqual(result["reason"], "reauth_successful")
        self.assertEqual(entry.options, {"fictional_option": 1})
        self.assertEqual(
            entry.data, {**original, c.CONST_CLOUD_PASSWORD: "fictional-new-password"}
        )

    async def test_reauth_cancel_from_rendered_schema_makes_no_request(self):
        entry = self.make_entry("plug")
        original = dict(entry.data)
        flow = ConfigFlow()
        flow.hass = self.hass
        flow.context = {"entry_id": entry.entry_id, "source": "reauth"}
        result = await flow.async_step_reauth(entry.data)
        submitted = result["data_schema"]({"flow_action": "cancel"})
        result = await flow.async_step_reauth_confirm(submitted)
        self.assertEqual(result["reason"], "user_cancelled")
        self.mocks["generate_token"].assert_not_awaited()
        self.assertEqual(entry.data, original)

    async def test_reauth_missing_and_blank_credentials_makes_no_request(self):
        entry = self.make_entry("plug")
        original = dict(entry.data)
        flow = ConfigFlow()
        flow.hass = self.hass
        flow.context = {"entry_id": entry.entry_id, "source": "reauth"}
        result = await flow.async_step_reauth(entry.data)
        for values in (
            {},
            {c.CONST_CLOUD_USERNAME: " ", c.CONST_CLOUD_PASSWORD: "fictional"},
            {c.CONST_CLOUD_PASSWORD: " "},
        ):
            submitted = result["data_schema"](values)
            result = await flow.async_step_reauth_confirm(submitted)
            self.assertEqual(result["step_id"], "reauth_confirm")
            self.assertTrue(result["errors"])
        self.mocks["generate_token"].assert_not_awaited()
        self.assertEqual(entry.data, original)

    async def test_reauth_same_account_trims_whitespace_without_case_folding(self):
        entry = self.make_entry("plug")
        flow = ConfigFlow()
        flow.hass = self.hass
        flow.context = {"entry_id": entry.entry_id, "source": "reauth"}
        result = await flow.async_step_reauth(entry.data)
        submitted = result["data_schema"](
            {
                c.CONST_CLOUD_USERNAME: " " + entry.data[c.CONST_CLOUD_USERNAME] + " ",
                c.CONST_CLOUD_PASSWORD: "fictional-new-password",
            }
        )
        with patch.object(
            self.hass.config_entries, "async_reload", new=AsyncMock(return_value=True)
        ):
            result = await flow.async_step_reauth_confirm(submitted)
        self.assertEqual(result["reason"], "reauth_successful")
        self.mocks["generate_token"].assert_awaited_once_with(
            "compatibility@example.invalid", "fictional-new-password"
        )

    async def test_partial_outage_logs_once_and_recovers(self):
        api = AsyncMock()
        api.get_plug_data.side_effect = EnecessApiError("temporary")
        api.get_plug_state.return_value = {
            "response": {"data": {"p": [{"id": 106, "val": 1}]}}
        }
        coordinator = EcoPlugCloudCoordinator(self.hass, self.make_entry("plug"), api)
        with self.assertLogs(
            "custom_components.enecess.ecoplug.coordinator", level="INFO"
        ) as logs:
            first = await coordinator._async_update_data()
            await coordinator._async_update_data()
            api.get_plug_data.side_effect = None
            api.get_plug_data.return_value = {"data": []}
            await coordinator._async_update_data()
        self.assertEqual(len(logs.records), 2)
        self.assertIn("recovered", logs.output[-1])
        self.assertTrue(first[runtime.PLUG_SERIAL].is_on)


class CloudApiTests(unittest.IsolatedAsyncioTestCase):
    def api(self, status, payload):
        response = MagicMock(status=status)
        response.json = AsyncMock(return_value=payload)
        session = MagicMock()
        session.get.return_value.__aenter__.return_value = response
        session.post.return_value.__aenter__.return_value = response
        return EnecessApi(session, "https://example.invalid")

    async def test_login_transport_failure_is_not_auth(self):
        with self.assertRaises(EnecessApiError):
            await self.api(503, {"status": 503}).generate_token(
                "fictional", "fictional"
            )
        api = self.api(200, None)
        api.session.post.return_value.__aenter__.side_effect = OSError(
            "Fictional network failure"
        )
        with self.assertRaises(EnecessApiError):
            await api.generate_token("fictional", "fictional")

    async def test_login_credential_rejection_is_auth(self):
        api = self.api(200, {"status": 400})
        with self.assertRaises(EnecessAuthError):
            await api.generate_token("fictional", "fictional")

    async def test_business_auth_codes_are_auth(self):
        for method in ("get_hardware_list", "get_passageway"):
            with self.subTest(method=method), self.assertRaises(EnecessAuthError):
                await getattr(self.api(200, {"status": 401}), method)("fictional", 0)

    async def test_invalid_payload_is_api_error(self):
        for payload in (None, [], {"status": 200, "data": "invalid"}):
            for method in ("get_hardware_list", "get_passageway", "generate_token"):
                with (
                    self.subTest(method=method, payload=payload),
                    self.assertRaises(EnecessApiError),
                ):
                    await getattr(self.api(200, payload), method)("fictional", 0)

    async def test_hardware_list_ignores_invalid_records_and_retains_valid_identity(self):
        cases = (
            (
                0,
                [
                    None,
                    {"id": None, "hardware_number": "FICTIONAL-NIL"},
                    {"id": "invalid", "hardware_number": "FICTIONAL-BAD-ID"},
                    {"id": True, "hardware_number": "FICTIONAL-BOOL"},
                    {"id": 1.5, "hardware_number": "FICTIONAL-FRACTION"},
                    {"id": 12},
                    {"id": 13, "hardware_number": 123},
                ],
                [
                    {"id": "17", "hardware_number": "FICTIONAL-MAIN"},
                    {"id": 0, "hardware_number": "FICTIONAL-MAIN-2"},
                    {"id": 18.0, "hardware_number": "FICTIONAL-MAIN-3"},
                ],
            ),
            (
                1,
                ["bad", {}, {"hardware_number": "FICTIONAL-SUB-invalid"}],
                [{"hardware_number": "FICTIONAL-SUB_2"}, {"hardware_number": "3"}],
            ),
            (
                2,
                [[], {}, {"hardware_number": " "}, {"hardware_number": None}],
                [{"hardware_number": "FICTIONAL-PLUG", "name": "Fixture"}],
            ),
        )
        for kind, invalid, valid in cases:
            with self.subTest(kind=kind):
                api = self.api(200, {"status": 200, "data": invalid + valid})
                self.assertEqual(await api.get_hardware_list("fictional", kind), valid)

    async def test_hardware_list_distinguishes_all_invalid_records_from_empty(self):
        for kind in (0, 1, 2):
            with self.subTest(kind=kind):
                for data in ([{}, None], [{}], None):
                    api = self.api(200, {"status": 200, "data": data})
                    with self.assertRaises(EnecessApiError):
                        await api.get_hardware_list("fictional", kind)
                api = self.api(200, {"status": 200, "data": []})
                self.assertEqual(await api.get_hardware_list("fictional", kind), [])

    async def test_api_errors_do_not_echo_response_secrets(self):
        with self.assertRaises(EnecessApiError) as error:
            await self.api(
                200, {"status": 500, "msg": "fictional-secret-token"}
            ).get_passageway("fictional", "fictional")
        self.assertNotIn("fictional-secret-token", str(error.exception))

    async def test_transport_auth_is_distinct_from_temporary_errors(self):
        for status in (401, 403):
            with self.assertRaises(EnecessAuthError):
                await self.api(status, None).get_passageway("fictional", "fictional")
        for status in (429, 500, 503):
            with self.assertRaises(EnecessApiError):
                await self.api(status, None).get_passageway("fictional", "fictional")
        api = self.api(200, {})
        api.session.get.return_value.__aenter__.side_effect = TimeoutError(
            "fictional-secret"
        )
        with self.assertRaises(EnecessApiError) as error:
            await api.get_passageway("fictional", "fictional")
        self.assertNotIn("fictional-secret", str(error.exception))
