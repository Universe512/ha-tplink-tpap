"""Offline login retry regressions for SMART polling and TPAP setup."""

import asyncio
import unittest
from unittest.mock import AsyncMock, Mock, patch

from test_upgrade import LEGACY, SHADOW, guard, record, transport
from test_switch_auth import (
    AuthenticationError, SmartDevice, SmartErrorCode, get_protocol,
)
from custom_components.tplink.kasa.exceptions import (
    DeviceError, KasaException, LoginBackoff, TimeoutError,
)
from custom_components.tplink.kasa.httpclient import HttpClient

CORRECTED = record({"un": "user@example.com", "pwd": "corrected"})
DERIVED = record({"tpap_shadow_v1_id2": "a" * 40})


class LoginTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.enterContext(patch.object(guard, "_pauses", {}))
        self.enterContext(patch.object(guard, "_blocks", {}))
        self.clock = self.enterContext(patch.object(guard, "monotonic", return_value=1))
        self.http = self.enterContext(patch.object(HttpClient, "post", side_effect=AssertionError))

    def tearDown(self):
        self.http.assert_not_called()

    def device(self, mode, saved=LEGACY, family="SMART.KASASWITCH"):
        config = transport(saved, family)._config
        device = SmartDevice(config.host, protocol=get_protocol(config))
        self.addAsyncCleanup(device.disconnect)
        client = device.protocol._transport
        # A configured switch with an expired session and four module reads.
        device._last_update_time = 1
        for name in ("get_device_info", "get_device_time", "get_led_info", "get_auto_off_config"):
            module = Mock(disabled=False)
            module.name = name
            module.query.return_value = {name: None}
            module._should_update.return_value = True
            device._modules[name] = module

        async def reply(params, *, step_name):
            await asyncio.sleep(0)
            if mode == "block":
                client._handle_login_error_code(
                    {"error_code": -2203, "error_info": {"lockedMinute": 2}}, step_name)
            if mode == "zero":
                client._handle_login_error_code(
                    {"error_code": -2203, "error_info": {"remainAttempts": 0}}, step_name)
            if mode == "register_timeout":
                raise TimeoutError("register timed out")
            if step_name == "pake_register":
                return SHADOW
            if mode == "timeout":
                raise TimeoutError("synthetic timeout")
            if mode == "reject":
                client._handle_login_error_code({"error_code": -2203}, step_name)
            if mode == "low":
                client._handle_login_error_code(
                    {"error_code": -100001, "error_info": {"remainAttempts": 2}}, step_name)
            return {}

        client._login = AsyncMock(side_effect=reply)
        client._build_share_params_from_register = Mock(return_value={})
        client._establish_session_from_share_result = Mock()
        return device, client

    async def test_rejected_update_stops_and_preserves_error(self):
        for family, saved in (("SMART.KASASWITCH", LEGACY), ("SMART.KASAPLUG", DERIVED)):
            device, client = self.device("reject", saved, family)
            for _ in range(2):
                with self.assertRaises(AuthenticationError) as ctx:
                    await device.update()
                self.assertEqual(ctx.exception.error_code, SmartErrorCode.STAT_ACCESS_ERROR)
            self.assertEqual(client._login.await_count, 2)  # register plus ONE proof

    async def test_recreated_transport_and_corrected_login(self):
        _, old = self.device("reject")
        with self.assertRaises(AuthenticationError):
            await old.perform_handshake()
        _, new = self.device("ok")
        with self.assertRaises(AuthenticationError):
            await new.perform_handshake()
        new._login.assert_not_awaited()
        _, corrected = self.device("ok", CORRECTED)
        await corrected.perform_handshake()
        self.assertEqual(corrected._login.await_count, 2)
        self.clock.return_value += 1800
        await new.perform_handshake()
        self.assertEqual(new._login.await_count, 2)

    async def test_concurrent_attempts_share_one_refusal(self):
        clients = [self.device("reject")[1] for _ in range(4)]
        results = await asyncio.gather(*(c.perform_handshake() for c in clients),
                                       return_exceptions=True)
        self.assertTrue(all(isinstance(x, AuthenticationError) for x in results))
        self.assertEqual(sum(c._login.await_count for c in clients), 2)

    async def test_lock_applies_to_corrected_password_until_deadline(self):
        device, original = self.device("block")
        with self.assertRaises(DeviceError) as ctx:
            await device.update()
        self.assertEqual(ctx.exception.error_code, SmartErrorCode.DEVICE_BLOCKED)
        original._login.assert_awaited_once()
        _, new = self.device("ok", CORRECTED)
        self.clock.return_value += 119
        with self.assertRaisesRegex(DeviceError, "1 seconds"):
            await new.perform_handshake()
        new._login.assert_not_awaited()
        self.clock.return_value += 1
        await new.perform_handshake()

    async def test_zero_attempts_uses_default_lock(self):
        _, old = self.device("zero")
        with self.assertRaises(DeviceError):
            await old.perform_handshake()
        _, new = self.device("ok", CORRECTED)
        with self.assertRaisesRegex(DeviceError, "1800 seconds"):
            await new.perform_handshake()
        new._login.assert_not_awaited()

    async def test_low_attempts_preserve_remaining_tries(self):
        _, client = self.device("low")
        for _ in range(2):
            with self.assertRaises(AuthenticationError):
                await client.perform_handshake()
        self.assertEqual(client._login.await_count, 2)

    async def test_timeout_backoff_reaches_cap_and_resets(self):
        for delay in (30, 60, 120, 240, 480, 960, 1920, 3600, 3600):
            device, client = self.device("timeout")
            with self.assertRaisesRegex(LoginBackoff, "sent no answer to pake_share"):
                await device.update()
            self.assertEqual(client._login.await_count, 2)
            self.clock.return_value += delay - 1
            _, retry = self.device("ok")
            with self.assertRaises(LoginBackoff):
                await retry.perform_handshake()
            retry._login.assert_not_awaited()
            self.clock.return_value += 1
        await retry.perform_handshake()
        self.assertFalse(guard._pauses)

    async def test_register_timeout_does_not_retry(self):
        device, client = self.device("register_timeout")
        with self.assertRaisesRegex(LoginBackoff, "register timed out"):
            await device.update()
        client._login.assert_awaited_once()

    async def test_locked_session_protects_other_clients(self):
        _, reporting = self.device("ok")
        _, existing = self.device("ok", CORRECTED)
        existing._encryption_session = Mock()
        with self.assertRaises(DeviceError):
            reporting._raise_if_session_lost(
                {"error_code": -40404, "error_info": {"lockedMinute": 4}})
        with self.assertRaisesRegex(DeviceError, "240 seconds"):
            await existing.send("{}")
        existing._login.assert_not_awaited()

    async def test_expired_session_rejected_once(self):
        device, client = self.device("reject")
        session = client._encryption_session = Mock()
        session.encrypt.return_value = (b"request", 1)
        client._ds_url = "http://192.0.2.10/session"
        with (
            patch.object(client, "_get_ssl_context", return_value=False),
            patch.object(client._http_client, "post", new=AsyncMock(
                return_value=(403, b'{"error_code":-40401}'))) as dropped,
            patch.object(device.protocol, "BACKOFF_SECONDS_AFTER_TIMEOUT", 0),
        ):
            with self.assertRaises(AuthenticationError):
                await device.update()
            dropped.assert_awaited_once()
            self.assertEqual(client._login.await_count, 2)

    async def test_cancellation_and_retry(self):
        _, client = self.device("ok")
        client._login.side_effect = asyncio.CancelledError()
        with self.assertRaises(asyncio.CancelledError):
            await client.perform_handshake()
        _, new = self.device("ok")
        with self.assertRaises(LoginBackoff):
            await new.perform_handshake()
        new._login.assert_not_awaited()
        self.clock.return_value += 30
        await new.perform_handshake()

    async def test_another_host_can_login(self):
        _, client = self.device("reject")
        with self.assertRaises(AuthenticationError):
            await client.perform_handshake()
        async with guard.login_guard("192.0.2.11", client.credentials_hash):
            pass

    async def test_stop_during_individual_module_query(self):
        device, _ = self.device("ok")
        for exc in [AuthenticationError("denied"), LoginBackoff("timeout"),
                    DeviceError("blocked", error_code=SmartErrorCode.DEVICE_BLOCKED)]:
            with patch.object(device.protocol, "query", side_effect=[KasaException("batch"), exc]) as query:
                with self.assertRaises(type(exc)) as ctx:
                    await device.update()
                self.assertIs(ctx.exception, exc)
                self.assertEqual(query.await_count, 2)

    async def test_normal_module_fallback_still_works(self):
        device, _ = self.device("ok")
        responses = [KasaException("unsupported"), {"get_device_info": {"device_on": True}}]
        with patch.object(device.protocol, "query", side_effect=responses):
            result = await device._handle_modular_update_error(
                KasaException("batch"), False, "test", {"unsupported": None, "get_device_info": None})
        self.assertEqual(result["unsupported"], SmartErrorCode.INTERNAL_QUERY_ERROR)
        self.assertTrue(result["get_device_info"]["device_on"])
