"""Run in a Home Assistant container. No live devices or user data."""

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, Mock, patch

from homeassistant.config_entries import ConfigEntryState
from homeassistant.exceptions import ConfigEntryNotReady

from custom_components import tplink
from custom_components.tplink.config_flow import TPLinkConfigFlow
from custom_components.tplink.kasa import Credentials, DeviceConfig
from custom_components.tplink.kasa.device_factory import get_protocol
from custom_components.tplink.kasa.deviceconfig import DeviceConnectionParameters, TpapParameters
from custom_components.tplink.kasa.transports import TpapTransport

MAC = "02:00:00:00:00:01"
HOST = "192.0.2.1"


def connection(family, kind):
    return DeviceConnectionParameters.from_values(
        family, kind, login_version=2, http_port=80,
        tpap=TpapParameters(tls=0, pake=[2], port=80) if kind == "TPAP" else None,
    )


def rediscovery(data):
    flow = TPLinkConfigFlow()
    flow.async_update_reload_and_abort = Mock(side_effect=lambda entry, data, reason: data)
    device = NS(config=DeviceConfig(
        HOST, connection_type=connection("SMART.KASASWITCH", "AES")))
    for state in (ConfigEntryState.SETUP_ERROR, ConfigEntryState.SETUP_RETRY):
        for host in (HOST, "192.0.2.2"):
            entry = NS(state=state, data=data)
            result = flow._update_config_if_entry_in_setup_error(entry, host, device)
            assert (result or data) == dict(data, host=host)


async def setup(data, wrong_mac=False):
    entry = NS(data=data, entry_id="test", unique_id=MAC, version=1, minor_version=5)
    hass = NS(data={}, config_entries=Mock())
    hass.config_entries.async_forward_entry_setups = AsyncMock()
    def save(entry, data):
        entry.data = json.loads(json.dumps(data))
    hass.config_entries.async_update_entry.side_effect = save

    async def simulated_device(config):
        client = get_protocol(config)._transport
        assert isinstance(client, TpapTransport)
        register = {"extra_crypt": {"type": "password_shadow", "params": {"passwd_id": 2}}}
        with (
            patch.object(client, "_login", side_effect=[register, {}]),
            patch.object(client, "_build_share_params_from_register", return_value={}),
            patch.object(client, "_establish_session_from_share_result"),
        ):
            await client.perform_login()
        return NS(mac="02:00:00:00:00:02" if wrong_mac else MAC, modules={},
                  alias="Test", model=data["model"], device_id="test-device", config=config,
                  credentials_hash=client.credentials_hash)

    with (
        patch.object(tplink, "create_async_tplink_clientsession", return_value=None),
        patch.object(tplink, "async_connect", side_effect=simulated_device),
        patch.object(tplink, "TPLinkDataUpdateCoordinator"),
        patch.object(tplink.dr, "async_get"),
    ):
        await tplink.async_setup_entry(hass, entry)
    hass.config_entries.async_forward_entry_setups.assert_awaited_once()
    assert entry.entry_id == "test" and entry.unique_id == MAC
    return entry.data


async def main():
    # Run stable and beta in separate Python processes with the same synthetic backup.
    backup = Path("/tmp/before-upgrade.json")
    stable = Path(tplink.__file__).with_name("manifest.json").read_text()
    version = json.loads(stable)["version"]
    if version == "2026.12.4":
        if not backup.exists():
            rows = []
            for model, family in [("HS200", "SMART.KASASWITCH"), ("KP125M", "SMART.KASAPLUG")]:
                config = DeviceConfig(HOST, credentials=Credentials("u@example.org", "test-only"),
                                      connection_type=connection(family, "TPAP"))
                rows.append(dict(model=model, host=HOST, alias="Test", uses_http=True,
                                 connection_parameters=config.connection_type.to_dict(),
                                 credentials_hash=get_protocol(config)._transport.credentials_hash))
            backup.write_text(json.dumps(rows))
        for data in json.loads(backup.read_text()):
            assert await setup(data) == data
        print("Stable entries loaded from synthetic backup")
        return

    # Test real 2026.12.5 records across versions in separate processes.
    converted = Path("/tmp/converted.json")
    if converted.exists():
        for data in json.loads(converted.read_text()):
            assert await setup(data) == data
        print(version, "reused converted credentials without reconfiguration")
    migrated = []
    for data in json.loads(backup.read_text()):
        if data["model"] == "HS200":
            rediscovery(data)
        try:
            await setup(data, wrong_mac=True)
        except ConfigEntryNotReady:
            pass
        else:
            raise AssertionError("Unexpected device identity accepted")
        updated = await setup(data)
        assert updated["credentials_hash"] != data["credentials_hash"]
        assert updated == dict(data, credentials_hash=updated["credentials_hash"])
        assert await setup(updated) == updated
        migrated.append(updated)
        if data["model"] == "HS200":
            rediscovery(updated)
        print(data["model"], "upgrade, identity check and restart passed")

    converted.write_text(json.dumps(migrated))


if __name__ == "__main__":
    asyncio.run(main())
