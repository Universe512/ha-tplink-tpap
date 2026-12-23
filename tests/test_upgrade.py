"""Exercise real transport and storage code with synthetic device replies only."""

import base64
import json
import unittest
from unittest.mock import AsyncMock, patch

from test_switch_auth import (
    AuthenticationError, Connection, Credentials, DeviceConfig, SmartErrorCode,
    TpapTransport, get_protocol, make_config, root,
)
from custom_components.tplink.kasa.deviceconfig import TpapParameters
from custom_components.tplink.kasa.exceptions import DeviceError, OwnerMismatchError
from custom_components.tplink.kasa.transports import login_guard as guard
from custom_components.tplink.switch_auth import keep_switch_login, login_error


def record(data):
    return base64.b64encode(json.dumps(data).encode()).decode()


LEGACY = record({"un": "user@example.com", "pwd": "test-only"})
SHADOW = {"extra_crypt": {"type": "password_shadow", "params": {"passwd_id": 2}}}


def transport(saved=LEGACY, family="SMART.KASASWITCH"):
    conn = Connection.from_values(
        family, "TPAP", login_version=2, http_port=80,
        tpap=TpapParameters(tls=0, port=80, pake=[2]),
    )
    cfg = DeviceConfig(
        host="192.0.2.10", credentials_hash=saved,
        connection_type=Connection.from_dict(conn.to_dict()),
    )
    return get_protocol(cfg)._transport


class UpgradeTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.enterContext(patch.object(guard, "_pauses", {}))
        self.enterContext(patch.object(guard, "_blocks", {}))

    async def login(self, client, register=SHADOW, reject=False):
        """Simulate only the network and session proof boundary."""
        with (
            patch.object(client, "_login", new_callable=AsyncMock,
                         side_effect=[register, {}]) as exchange,
            patch.object(client, "_build_share_params_from_register", return_value={}) as build,
            patch.object(client, "_establish_session_from_share_result",
                         side_effect=AuthenticationError("denied") if reject else None),
        ):
            await client.perform_login()
            self.assertEqual(exchange.await_count, 2)
            return build.call_args.args[1]

    async def test_previous_entry_upgrade_and_two_restarts(self):
        for family in ("SMART.KASAPLUG", "SMART.KASASWITCH"):
            client = transport(family=family)
            self.assertIsInstance(client, TpapTransport)
            self.assertEqual(client._credentials, Credentials("user@example.com", "test-only"))
            proof_input = await self.login(client)
            saved = client.credentials_hash
            self.assertNotEqual(saved, LEGACY)
            decoded = json.loads(base64.b64decode(saved))
            self.assertEqual(set(decoded), {"tpap_shadow_v1_id2"})
            self.assertEqual(decoded["tpap_shadow_v1_id2"], proof_input)
            self.assertNotIn("test-only", str(decoded))
            for _ in range(2):
                restored = transport(saved, family)
                self.assertIsNone(restored._credentials)
                self.assertEqual(await self.login(restored), proof_input)
                self.assertEqual(restored.credentials_hash, saved)

    async def test_failed_session_never_promotes_candidate(self):
        client = transport()
        before = client.credentials_hash
        with self.assertRaises(AuthenticationError):
            await self.login(client, reject=True)
        self.assertEqual(client.credentials_hash, before)

    async def test_unsupported_formats_and_families_keep_previous_login(self):
        for family, register in [
            ("SMART.KASAPLUG", {}),
            ("SMART.KASASWITCH", {"extra_crypt": {"type": "password_shadow",
                                                   "params": {"passwd_id": 4}}}),
            ("SMART.TAPOPLUG", SHADOW),
        ]:
            client = transport(family=family)
            before = client.credentials_hash
            await self.login(client, register)
            self.assertEqual(client.credentials_hash, before)

    async def test_changed_format_stops_before_proof(self):
        original = transport()
        await self.login(original)
        client = transport(original.credentials_hash)
        with patch.object(client, "_login", return_value={}) as exchange:
            with self.assertRaisesRegex(AuthenticationError, "format changed"):
                await client.perform_login()
            exchange.assert_awaited_once()
            self.assertEqual(exchange.await_args.kwargs["step_name"], "pake_register")

    async def test_reject_malformed_records(self):
        for value in ("!", record([]), record({"tpap_shadow_v1_id2": "z"*40}),
                      record({"tpap_shadow_v1_id2": "a"*40, "unexpected": 1})):
            self.assertFalse(TpapTransport.is_transport_credentials_hash(value))

    async def test_wrong_owner_stops_before_login(self):
        client = transport()
        client._tpap.owner = "0" * 32
        with patch.object(client, "_login") as exchange:
            with self.assertRaises(OwnerMismatchError) as caught:
                await client.perform_login()
            exchange.assert_not_awaited()
        self.assertEqual(login_error(caught.exception, "invalid_auth"), "tpap_wrong_owner")

    async def test_device_lockout_and_generic_errors(self):
        with self.assertRaises(DeviceError) as caught:
            transport()._handle_login_error_code(
                {"error_code": SmartErrorCode.STAT_ACCESS_ERROR.value,
                 "error_info": {"lockedMinute": 2}}, "pake_share")
        self.assertIn("120 seconds", str(caught.exception))
        self.assertEqual(login_error(caught.exception, "cannot_connect"), "tpap_locked")
        self.assertEqual(login_error(AuthenticationError(), "invalid_auth"), "invalid_auth")
        strings = json.loads((root / "custom_components/tplink/translations/en.json").read_text(
            encoding="utf-8"))["config"]["error"]
        self.assertIn("tpap_wrong_owner", strings)
        self.assertIn("{error}", strings["tpap_locked"])

    async def test_rediscovery_is_narrow(self):
        saved = transport()._config.connection_type.to_dict()
        self.assertTrue(keep_switch_login(saved, make_config()))
        self.assertFalse(keep_switch_login(None, make_config()))
        self.assertFalse(keep_switch_login(saved, make_config(encryption="KLAP")))
        self.assertFalse(keep_switch_login(saved, make_config("SMART.KASAPLUG")))
        self.assertFalse(keep_switch_login(dict(saved, https=True), make_config()))
        https = make_config()
        https.connection_type.https = True
        self.assertFalse(keep_switch_login(saved, https))
        self.assertFalse(keep_switch_login(dict(saved, encryption_type="AES"), make_config()))
