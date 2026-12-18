"""Offline switch setup tests. Run with the manifest dependencies installed."""

import sys
import unittest
from pathlib import Path
from types import ModuleType
from unittest.mock import AsyncMock, patch

# Load the integration's isolated library without booting Home Assistant.
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
package = ModuleType("custom_components.tplink")
package.__path__ = [str(root / "custom_components/tplink")]
import custom_components
custom_components.tplink = package
sys.modules[package.__name__] = package

from custom_components.tplink.kasa import AuthenticationError, Credentials, Device, DeviceConfig
from custom_components.tplink.kasa.deviceconfig import DeviceConnectionParameters as Connection
from custom_components.tplink.kasa.device_factory import get_protocol
from custom_components.tplink.kasa.exceptions import SmartErrorCode
from custom_components.tplink.kasa.httpclient import HttpClient
from custom_components.tplink.kasa.smart import SmartDevice
from custom_components.tplink.kasa.transports import AesTransport, TpapTransport
from custom_components.tplink.switch_auth import async_connect


def make_config(family="SMART.KASASWITCH", encryption="AES"):
    return DeviceConfig(
        host="192.0.2.1",
        credentials=Credentials("user@example.com", "test-only"),
        connection_type=Connection.from_values(
            family, encryption, login_version=2, http_port=8080
        ),
    )


class TestSwitch(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.post = self.enterContext(patch.object(HttpClient, "post", new_callable=AsyncMock))
        self.post.return_value = (200, {"error_code": 1003})

    async def test_discovered_and_saved_switch(self):
        original = SmartDevice.update
        async def update(device, *args, **kwargs):
            if not isinstance(device.protocol._transport, TpapTransport):
                return await original(device, *args, **kwargs)
            # Stand in for a successful TPAP read without connecting to hardware.
            return None

        with patch.object(SmartDevice, "update", update):
            for discovered in (True, False):
                config = make_config()
                initial = SmartDevice(config.host, protocol=get_protocol(config)) if discovered else None
                device = await async_connect(config, initial)
                self.assertEqual(config.connection_type.encryption_type.value, "AES")
                self.assertIsNone(device.config.aes_keys)
                conn = device.config.connection_type
                self.assertEqual(conn.encryption_type.value, "TPAP")
                self.assertEqual(conn.tpap.pake, [2])
                self.assertEqual(conn.tpap.port, 8080)
                self.assertEqual(conn.tpap.tls, 0)
                saved = DeviceConfig(
                    host=config.host, credentials_hash=device.credentials_hash,
                    connection_type=Connection.from_dict(conn.to_dict()),
                )
                restored = await async_connect(saved)
                self.assertIsInstance(restored.protocol._transport, TpapTransport)
                self.assertEqual(restored.protocol._transport._credentials, config.credentials)
                await device.disconnect()
                await restored.disconnect()
        self.assertEqual(self.post.await_count, 2)

    async def test_rejected_tpap_is_not_retried(self):
        config = make_config()
        with patch.object(TpapTransport, "perform_handshake", side_effect=AuthenticationError("denied")) as login:
            with self.assertRaisesRegex(AuthenticationError, "denied"):
                await async_connect(config)
            login.assert_awaited_once()
        self.assertEqual(self.post.await_count, 1)
        self.assertEqual(config.connection_type.encryption_type.value, "AES")

    async def test_no_switch_on_login_error(self):
        with patch.object(AesTransport, "perform_handshake"), patch.object(
            AesTransport, "perform_login", side_effect=AuthenticationError(
                "rejected login", error_code=SmartErrorCode.TRANSPORT_UNKNOWN_CREDENTIALS_ERROR
            )
        ), patch.object(TpapTransport, "perform_handshake") as login:
            with self.assertRaisesRegex(AuthenticationError, "rejected login"):
                await async_connect(make_config())
            login.assert_not_awaited()

    async def test_other_devices_and_missing_credentials(self):
        no_login = make_config()
        no_login.credentials = None
        with patch.object(TpapTransport, "perform_handshake") as login:
            for config in (make_config("SMART.KASAPLUG"), make_config("SMART.TAPOSWITCH"), no_login):
                with self.assertRaises(AuthenticationError):
                    await async_connect(config)
            self.post.return_value = (200, {"error_code": SmartErrorCode.LOGIN_ERROR.value})
            with self.assertRaises(AuthenticationError):
                await async_connect(make_config())
            login.assert_not_awaited()

    async def test_no_tls_downgrade_or_klap_retry(self):
        from custom_components.tplink.kasa.transports.aestransport import AesHandshakeError
        for encryption in ("AES", "KLAP", "TPAP"):
            config = make_config(encryption=encryption)
            config.connection_type.https = encryption == "AES"
            error = AesHandshakeError(
                "rejected", error_code=SmartErrorCode.TRANSPORT_UNKNOWN_CREDENTIALS_ERROR
            )
            with patch.object(Device, "connect", side_effect=error) as connect:
                with self.assertRaises(AesHandshakeError):
                    await async_connect(config)
                connect.assert_awaited_once_with(config=config)

    async def test_normal_connections_are_untouched(self):
        for encryption in ("XOR", "KLAP", "AES", "TPAP"):
            config = make_config(encryption=encryption)
            with patch.object(Device, "connect") as connect:
                self.assertIs(await async_connect(config), connect.return_value)
                connect.assert_awaited_once_with(config=config)


if __name__ == "__main__":
    unittest.main()
