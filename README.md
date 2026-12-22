# TP-Link Smart Home with TPAP

![Plug with wireless signal](custom_components/tplink/brand/icon.png)

This community build adds local TPAP authentication to Home Assistant's TP-Link Smart Home integration. [Stable release 2026.12.4](https://github.com/Universe512/ha-tplink-tpap/releases/tag/2026.12.4) includes both the smart plug fix and the switch fix for handshake error 1003.

> **This replaces the built-in `tplink` integration for every TP-Link device while installed.** Back up Home Assistant first. This build stays on its own version when you update Core. Check for native support and compatibility before upgrading. Do not install alongside another `tplink` override.

## Testing 2026.12.5b1

**Before updating, create a Home Assistant backup that includes your configuration and the current integration.** Keep it private. In HACS, enable beta versions for this repository, select `2026.12.5b1`, download it and restart Home Assistant. Stable users can stay on `2026.12.4`.

Existing users should leave devices and entries in place. The beta reads the previous credentials, keeps the same entry IDs and does not require a migration step. When a Kasa switch comes back online advertising AES after a failed startup, discovery can update its address without discarding its saved TPAP login. A real change of firmware, account or password may still require reauthentication.

For Kasa plugs and switches requesting `password_shadow` ID 2, the beta uses the saved login to produce a password-derived value. It reads that value back and uses it for the normal login. Home Assistant saves the new format after a successful connection. Other formats retain their current storage. No extra password attempt is made for conversion.

After restarting, check the existing entities and confirm they reconnect after a second restart. Report the model, hardware revision, firmware build, Core version and any error code. Leave out credentials, network addresses and raw logs. The beta adds specific English messages for a mismatched owner and a temporary device lockout.

**Returning to 2026.12.4 after conversion** requires restoring the pre-upgrade configuration with the old integration, or signing back in for affected devices. The older integration cannot read the new format. Restoring a backup also reverts later changes to the restored configuration.

## Device compatibility

| Device | Status | What we know |
| --- | --- | --- |
| KP125M smart plug | Confirmed working | Two plugs connected using TPAP on Home Assistant Core 2026.12.2. |
| HS200 wall switch | [Official firmware fix available](https://community.tp-link.com/us/smart-home/forum/topic/876446?page=6&sortDir=ASC) | For hardware V5.26 and V5.46, try firmware 1.4.1 with Home Assistant’s built-in integration first. [A tester also confirmed our workaround on two HS200s](https://github.com/home-assistant/core/issues/198067#issuecomment-7828827052). |
| HS210 wall switch | Unconfirmed | We have no confirmation that firmware 1.4.1 fixes the HS210 or that our fallback works on a physical HS210. |
| Legacy Kasa devices | Existing protocol support retained | Devices using XOR or KLAP keep their usual connection method. Individual models have not all been tested. |

Hardware revision and firmware build can affect results even within one model. This integration targets Home Assistant Core 2026.12.2. Later Core versions are unverified.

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

The integration uses TPAP when the device advertises it. Reauthenticate the existing entry with the owning TP-Link account so Home Assistant can save the new connection settings. Other devices keep using their own connection methods.

### HS200 or HS210 reports `Unable to complete handshake` with error `1003`

**HS200 (V5.26 and V5.46).** [TP-Link announced firmware 1.4.1](https://community.tp-link.com/us/smart-home/forum/topic/876446?page=6&sortDir=ASC) to fix the Home Assistant connection failure introduced in 1.4.0 Build 260910. [An HS200 owner confirmed recovery on 1.4.1 Build 261204 Rel. 101613](https://github.com/home-assistant/core/issues/194200#issuecomment-7917924657). Check the Kasa app for the update. If you use the built-in integration, retry the existing entry after updating and reauthenticate if prompted. If it reconnects, you can skip this override for that switch.

**HS210.** The HS200 announcement does not cover the HS210. If you test an HS210, please include whether you used the built-in integration or this HACS build.

**If error 1003 persists**

[One HS200 owner compared two switches from the same pack](https://github.com/python-kasa/python-kasa/issues/1847). The switch on firmware 1.0.3 worked. On 1.4.0, enabling Third-Party Compatibility made the switch advertise AES, but it rejected the handshake **before Home Assistant sent a password**. With the setting off, it advertised TPAP. This explains why changing a password may have no effect and why the same compatibility setting can give different results across devices.

**2026.12.4** tries TPAP once for that Kasa switch when the initial AES handshake fails with error 1003. After a successful connection, Home Assistant saves the working settings for that switch. The fallback does not retry a rejected password or replay a power command. It is based on [HS200 and HS210 field reports](https://github.com/home-assistant/core/issues/196390) and has passed offline tests.

If you try this workaround, install 2026.12.4 and reconfigure one affected switch. Check its current state and reload the entry to confirm it reconnects. Stop after a failed login to avoid lockout. When reporting results, include the hardware revision, full firmware build, Home Assistant version and error code. Omit addresses and credentials.

## Install with HACS

[Open this custom repository in HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=Universe512&repository=ha-tplink-tpap&category=integration)

1. In HACS, open the three-dot menu and choose **Custom repositories**.
2. Paste `https://github.com/Universe512/ha-tplink-tpap`, choose **Integration** and select **Add**.
3. Find **TP-Link Smart Home (TPAP)** in HACS, select **Download**, then restart Home Assistant.
4. Open **Settings → Devices & services**. For an existing device, use **Reauthenticate** or **Reconfigure** on its entry to keep its entity IDs. For a new device, configure the discovered device or select **Add integration → TP-Link Smart Home (TPAP)** and enter its local IP address.
5. Sign in with the TP-Link account that owns the plug. Confirm that the switch shows its current state. Only test switching when the connected equipment can safely lose power.

For manual installation, download [TP-Link-2026.12.4.zip](https://github.com/Universe512/ha-tplink-tpap/releases/download/2026.12.4/TP-Link-2026.12.4.zip), extract it and copy only `custom_components/tplink` into your HA configuration's `custom_components` directory. Verify that `custom_components/tplink/manifest.json` exists. Restart and follow steps 4–5.

## Privacy and troubleshooting

Stable 2026.12.4 and some beta connection methods store **recoverable TP-Link credentials** in local HA configuration. The beta's derived value is also a sensitive reusable login secret. Updating cannot remove passwords from old backups. Protect your configuration and backups. Enter credentials only in Home Assistant. Never attach config entries, credentials, raw diagnostics or unredacted logs to issues.

- **Still seeing unsupported TPAP?** Check the installation path and restart Core. Look for the custom integration warning for `tplink` in the logs.
- **No discovery?** Try the plug's IP address. Verify HA can reach the plug across any network boundaries.
- **Authentication failed?** Use the owning account. A saved KLAP login cannot be reused for TPAP. Check [Home Assistant's TP-Link guidance](https://www.home-assistant.io/integrations/tplink/#third-party-compatibility) for model-specific compatibility settings.

## Roll back or return to stock

If you installed 2026.12.5b1, follow the [beta rollback guidance](#testing-2026125b1) above.

To return to the previous stable version, reinstall [2026.12.3](https://github.com/Universe512/ha-tplink-tpap/releases/tag/2026.12.3) and restart Home Assistant. That version lacks the switch fallback for error 1003.

Remove the download from HACS, or move the manually installed `tplink` directory outside `custom_components`. Restart Home Assistant. Keep existing device entries. Devices that require TPAP may stay unavailable until the built-in version supports them. Restore your backup if needed.

## Credits and license

Thanks to [thehamsti](https://github.com/thehamsti/ha-tplink-tpap) for the rediscovery and password-shadow approach and [milagrofrost](https://github.com/milagrofrost/ha-kasa-tpap) for examples of handling account and lockout errors.

Based on [Home Assistant Core 2026.12.2](https://github.com/home-assistant/core/tree/2026.12.2/homeassistant/components/tplink) (Apache-2.0) and [python-kasa 0.13.0](https://github.com/python-kasa/python-kasa) (GPL-3.0-or-later), with the TPAP runtime changes by [ZeliardM and contributors in PR #1592](https://github.com/python-kasa/python-kasa/pull/1592). The bundled library uses private imports so other integrations can keep using stock python-kasa. The combined distribution is provided under [GPL-3.0-or-later](LICENSE). See [notices](custom_components/tplink/NOTICE.txt) and the [Home Assistant license](custom_components/tplink/LICENSE-HA.md).

This is an independent community build. Prefer the built-in integration once it supports your firmware.
