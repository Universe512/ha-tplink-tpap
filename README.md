# TP-Link Smart Home with TPAP

![Plug with wireless signal](custom_components/tplink/brand/icon.png)

Use Kasa plugs that report **unsupported encryption type TPAP** in Home Assistant. This community build adds local TPAP authentication to the TP-Link Smart Home integration. Two KP125M plugs were confirmed working on Home Assistant Core 2026.12.2. Other TPAP devices and later Core versions are unverified.

> **This replaces the built-in `tplink` integration for every TP-Link device while installed.** Back up Home Assistant first. This build stays on its own version when you update Core. Check for native support and compatibility before upgrading. Do not install alongside another `tplink` override.

## Why did my device stop working after a firmware update?

A plug can still work in the Kasa app while Home Assistant shows it as unavailable. Home Assistant talks directly to the device on your local network. A firmware update can change how the device accepts that connection, even when your Wi-Fi and TP-Link password stay the same.

Two devices on the same account can use different connection methods. The model, hardware revision and firmware build all matter. [The python-kasa project documents how these methods evolved](https://python-kasa.readthedocs.io/en/latest/topics.html). Each device uses the method its firmware supports.

| Connection method | How it works |
| --- | --- |
| Legacy XOR | Older Kasa devices accept local commands without a TP-Link account login. |
| AES-based login | Home Assistant and the device exchange a key to set up an encrypted connection before login. |
| KLAP | Both sides use a different handshake to verify the connection and establish an encrypted session. |
| [TPAP](https://github.com/python-kasa/python-kasa/pull/1592) | Newer firmware on some devices uses a different password verification process. A saved KLAP login cannot be reused for this step. |

## Which fix applies to my device?

### Plug reports `unsupported encryption type TPAP`

If Home Assistant reports this during setup or reconfiguration, it has found the device but cannot use the connection method the device announced. An existing plug may first show `403 to handshake1` because Home Assistant still has its old KLAP settings. [See the KP125M firmware report](https://github.com/home-assistant/core/issues/198067).

**[Stable 2026.12.3](https://github.com/Universe512/ha-tplink-tpap/releases/tag/2026.12.3)** adds TPAP support. Reauthenticate the existing entry with the owning TP-Link account so Home Assistant can save the new connection settings. Other devices keep using their own connection methods.

### HS200 or HS210 reports `Unable to complete handshake` with error `1003`

[One HS200 owner compared two switches from the same pack](https://github.com/python-kasa/python-kasa/issues/1847). The switch on firmware 1.0.3 worked. On 1.4.0, enabling Third-Party Compatibility made the switch advertise AES, but it rejected the handshake **before Home Assistant sent a password**. With the setting off, it advertised TPAP. This explains why changing a password may have no effect and why the same compatibility setting can give different results across devices.

**[Beta 2026.12.4b1](https://github.com/Universe512/ha-tplink-tpap/releases/tag/2026.12.4b1)** tries TPAP once for that Kasa switch when the initial AES handshake fails with error 1003. After a successful connection, Home Assistant saves the working settings for that switch. The fallback does not retry a rejected password or replay a power command. It is based on [HS200 and HS210 field reports](https://github.com/home-assistant/core/issues/196390) and has passed offline tests. Physical switch testing of this build is pending.

Check for a firmware update first. If you still see this error, follow the beta release instructions to reconfigure one switch. Check its current state and reload the entry to confirm it reconnects. Stop after a failed login to avoid lockout. When reporting results, include the hardware revision, full firmware build, Home Assistant version and error code. Omit addresses and credentials.

## Install with HACS

[Open this custom repository in HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=Universe512&repository=ha-tplink-tpap&category=integration)

1. In HACS, open the three-dot menu and choose **Custom repositories**.
2. Paste `https://github.com/Universe512/ha-tplink-tpap`, choose **Integration** and select **Add**.
3. Find **TP-Link Smart Home (TPAP)** in HACS, select **Download**, then restart Home Assistant.
4. Open **Settings → Devices & services**. For an existing plug, use **Reauthenticate** or **Reconfigure** on its entry to keep its entity IDs. For a new plug, configure the discovered device or select **Add integration → TP-Link Smart Home (TPAP)** and enter its local IP address.
5. Sign in with the TP-Link account that owns the plug. Confirm that the switch shows its current state. Only test switching when the connected equipment can safely lose power.

For manual installation, download the source ZIP from [Releases](https://github.com/Universe512/ha-tplink-tpap/releases), extract it and copy only `custom_components/tplink` into your HA configuration's `custom_components` directory. Verify that `custom_components/tplink/manifest.json` exists. Restart and follow steps 4–5.

## Privacy and troubleshooting

TPAP stores **recoverable TP-Link credentials** in local HA configuration. Protect your configuration and backups. Enter credentials only in Home Assistant. Never attach config entries, credentials, raw diagnostics or unredacted logs to issues.

- **Still seeing unsupported TPAP?** Check the installation path and restart Core. Look for the custom integration warning for `tplink` in the logs.
- **No discovery?** Try the plug's IP address. Verify HA can reach the plug across any network boundaries.
- **Authentication failed?** Use the owning account. A saved KLAP login cannot be reused for TPAP. Check [Home Assistant's TP-Link guidance](https://www.home-assistant.io/integrations/tplink/#third-party-compatibility) for model-specific compatibility settings.

## Remove or return to stock

Remove the download from HACS, or move the manually installed `tplink` directory outside `custom_components`. Restart Home Assistant. Keep existing device entries. Devices that require TPAP may stay unavailable until the built-in version supports them. Restore your backup if needed.

## Credits and license

Based on [Home Assistant Core 2026.12.2](https://github.com/home-assistant/core/tree/2026.12.2/homeassistant/components/tplink) (Apache-2.0) and [python-kasa 0.13.0](https://github.com/python-kasa/python-kasa) (GPL-3.0-or-later), with the TPAP runtime changes by [ZeliardM and contributors in PR #1592](https://github.com/python-kasa/python-kasa/pull/1592). The bundled library uses private imports so other integrations can keep using stock python-kasa. The combined distribution is provided under [GPL-3.0-or-later](LICENSE). See [notices](custom_components/tplink/NOTICE.txt) and the [Home Assistant license](custom_components/tplink/LICENSE-HA.md).

This is an independent community build. Prefer the built-in integration once it supports your firmware.
