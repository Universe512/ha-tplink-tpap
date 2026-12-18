# TP-Link Smart Home with TPAP

![Plug with wireless signal](custom_components/tplink/brand/icon.png)

Use Kasa plugs that report **unsupported encryption type TPAP** in Home Assistant. This community build adds local TPAP authentication to the TP-Link Smart Home integration. Two KP125M plugs were confirmed working on Home Assistant Core 2026.12.2. Other TPAP devices and later Core versions are unverified.

> **This replaces the built-in `tplink` integration for every TP-Link device while installed.** Back up Home Assistant first. This build stays on its own version when you update Core. Check for native support and compatibility before upgrading. Do not install alongside another `tplink` override.

## HS200 and HS210 testing

The 2026.12.4b1 test build tries TPAP once when a Kasa switch rejects the AES handshake with error 1003 before login. The change is based on [Core issue 196390](https://github.com/home-assistant/core/issues/196390) and has passed simulated tests. Physical switch testing is pending.

Check for a firmware update first. Record the hardware revision and full firmware build because different builds share the same version number. With this build installed, reconfigure the existing switch and sign in with the owning account. Verify that the switch reports its current state, then reload the entry to check persistence. Avoid repeated attempts after a failed login. If reporting results, include the HA version and error code, and omit identifiers, addresses and credentials.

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
