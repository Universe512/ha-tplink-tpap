# TP-Link Smart Home with TPAP

![Plug with wireless signal](custom_components/tplink/brand/icon.png)

This community build adds local TPAP authentication to Home Assistant's TP-Link Smart Home integration. [Stable release 2026.12.5](https://github.com/Universe512/ha-tplink-tpap/releases/tag/2026.12.5) protects saved switch logins during rediscovery and improves credential storage for compatible Kasa devices.

> **This replaces the built-in `tplink` integration for every TP-Link device while installed.** Back up Home Assistant first. This build stays on its own version when you update Core. Check for native support and compatibility before upgrading. Do not install alongside another `tplink` override.

## Optional prerelease 2026.12.6b1

Back up your configuration and integration, then enable prereleases for this repository in Marketplace or HACS. Download **2026.12.6b1** and restart Home Assistant. Leave existing entries in place. The credential format is unchanged from 2026.12.5.

- A rejected login or reported device lock stops the current set of sensor queries. Home Assistant receives the specific failure instead of a missing device information error.
- After a TPAP rejection, the same saved login at that address pauses for 30 minutes. Corrected credentials can be tried immediately unless the device reports a lock. If the device reports three or fewer attempts remaining on a failed password proof, the same cooldown applies.
- A device lock applies to all accounts at that address for the reported duration, or 30 minutes if no duration is given.
- A TPAP login timeout starts a 30-second pause. Consecutive failures double the pause up to one hour. Successful login clears the delay for those credentials.

These limits are shared by connections in the running integration. Restarting Core clears the in-memory timers. A lock on the device can outlast the restart. Wait for the device lock to expire before trying again.

**Testing and rollback.** The new retry protections have been tested with simulated device replies. Please avoid intentionally failing logins on hardware. For a routine beta test, confirm your existing devices and sensors reconnect. To return to 2026.12.5, select that version and restart Core. Users coming directly from 2026.12.4 should also read the credential conversion and rollback notes below.

## Updating to 2026.12.5

**Back up Home Assistant before updating.** Include your configuration and the installed integration. Keep the backup private so you can [roll back](#roll-back-or-return-to-stock) without signing in again.

Update through Marketplace (formerly HACS) and restart Home Assistant. If you installed manually, follow the [ZIP instructions](#install-with-hacs). Leave existing entries in place. No manual migration or re-pairing is expected. Check that your existing entities reconnect after startup.

- When a Kasa switch returns after a failed startup and advertises AES, discovery can update its address without discarding a saved TPAP login.
- For Kasa plugs and switches requesting `password_shadow` ID 2, the integration reads back the new password-derived value and uses it for the normal login. It saves the converted record only after a successful connection. Conversion adds no extra login attempt.
- English setup messages now distinguish a different owning account from a temporary device lockout. Diagnostics redact additional sensitive fields.

## Device compatibility

Hardware and firmware both matter. The same firmware number can mean different things on a plug and a switch.

| Device | Hardware | Firmware | Result |
| --- | --- | --- | --- |
| KP125M | 1.0 | 1.4.1 Build 260721 | Two plugs connected via TPAP. Both logins converted automatically and worked in fresh sessions. |
| HS200 | 5.0 | 1.0.11 Build 230908 | Four switches reconnected using legacy XOR. |
| HS200 | 5.26 | 1.4.1 Build 261204 | [An owner confirmed the built-in integration works](https://github.com/home-assistant/core/issues/196390#issuecomment-7960538678). Try it first. |
| HS200 | 5.46 | 1.4.1 | [TP-Link announced a firmware fix](https://community.tp-link.com/us/smart-home/forum/topic/876446?page=6&sortDir=ASC). Try the built-in integration first. |
| HS200 | Unreported | Unreported | [A tester recovered two switches](https://github.com/home-assistant/core/issues/198067#issuecomment-7828827052) with the error 1003 workaround in 2026.12.4b1. |
| HS210 | 3.0 | 1.0.10 Build 240122 | One three-way switch reconnected using legacy XOR. |
| HS210 | Unreported | 1.4.0 | **Unconfirmed.** We still need a physical test of this integration's TPAP fallback for error 1003. |

Other XOR and KLAP devices keep their existing connection methods. We have not tested every model.

## Upgrade test results

**Physical devices on Core 2026.12.2.** We upgraded directly from 2026.12.2.1 to 2026.12.5b1. The stable release uses the same integration code. All seven devices reconnected without reconfiguration. All 70 registered entity IDs were preserved, including 47 enabled entities. No additional entities became unavailable or unknown. Fresh read-only connections verified each device's identity and power state. We did not toggle any loads.

**Automated tests on Core 2026.12.2 and 2026.12.3.** The [test workflow](.github/workflows/tests.yml) runs 28 offline tests and separate container checks with simulated HS200 and KP125M devices. These check upgrades from 2026.12.4 and 2026.12.5, saved login reuse, identity checks and rollback with synthetic records. The physical HS210 test covers legacy firmware only.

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

**2026.12.5** tries TPAP once for that Kasa switch when the initial AES handshake fails with error 1003. After a successful connection, Home Assistant saves the working settings for that switch. The fallback does not retry a rejected password or replay a power command. It is based on [HS200 and HS210 field reports](https://github.com/home-assistant/core/issues/196390) and has passed offline tests.

If you try this workaround, try 2026.12.5 and reconfigure only a switch that still fails. Check its current state and reload the entry to confirm it reconnects. Stop after a failed login to avoid lockout. When reporting results, include the hardware revision, full firmware build, Home Assistant version and error code. Omit addresses and credentials.

## Install with HACS

[Open this custom repository in HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=Universe512&repository=ha-tplink-tpap&category=integration)

1. In Marketplace or HACS, open the three-dot menu and choose **Custom repositories**.
2. Paste `https://github.com/Universe512/ha-tplink-tpap`, choose **Integration** and select **Add**.
3. Find **TP-Link Smart Home (TPAP)** in HACS, select **Download**, then restart Home Assistant.
4. Open **Settings → Devices & services**. For an existing device, use **Reauthenticate** or **Reconfigure** on its entry to keep its entity IDs. For a new device, configure the discovered device or select **Add integration → TP-Link Smart Home (TPAP)** and enter its local IP address.
5. Sign in with the TP-Link account that owns the device. Confirm that the switch shows its current state. Only test switching when the connected equipment can safely lose power.

For manual installation, download [TP-Link-2026.12.5.zip](https://github.com/Universe512/ha-tplink-tpap/releases/download/2026.12.5/TP-Link-2026.12.5.zip), extract it and copy only `custom_components/tplink` into your HA configuration's `custom_components` directory. Verify that `custom_components/tplink/manifest.json` exists. Restart and follow steps 4–5.

## Privacy and troubleshooting

Connection methods outside the supported conversion can still store **recoverable TP-Link credentials** in local HA configuration. The derived value is also a sensitive reusable login secret. Updating cannot remove passwords from old backups. Protect your configuration and backups. Enter credentials only in Home Assistant. Never attach config entries, credentials, raw diagnostics or unredacted logs to issues.

- **Still seeing unsupported TPAP?** Check the installation path and restart Core. Look for the custom integration warning for `tplink` in the logs.
- **No discovery?** Try the plug's IP address. Verify HA can reach the plug across any network boundaries.
- **Authentication failed?** Use the owning account. A saved KLAP login cannot be reused for TPAP. Check [Home Assistant's TP-Link guidance](https://www.home-assistant.io/integrations/tplink/#third-party-compatibility) for model-specific compatibility settings.

## Roll back or return to stock

**Returning to [2026.12.4](https://github.com/Universe512/ha-tplink-tpap/releases/tag/2026.12.4).** That release cannot read converted credentials. Restore the pre-upgrade configuration with the old integration to avoid signing in again. This also reverts later changes to the restored configuration. If you downgrade only the integration, affected devices may need reauthentication.

**Returning to the built-in integration.** Remove the download from HACS, or move the manually installed `tplink` directory outside `custom_components`. Restart Home Assistant. Keep existing device entries. Devices that require TPAP may stay unavailable until the built-in version supports them. Restore your backup if needed.

## Credits and license

The beta's retry handling follows the [session loss report](https://github.com/python-kasa/python-kasa/pull/1592#issuecomment-7795935493) and design discussions in [python-kasa #1913](https://github.com/python-kasa/python-kasa/pull/1913) and [ZeliardM/python-kasa #21](https://github.com/ZeliardM/python-kasa/pull/21).

Thanks to [thehamsti](https://github.com/thehamsti/ha-tplink-tpap) for the rediscovery and password-shadow approach and [milagrofrost](https://github.com/milagrofrost/ha-kasa-tpap) for examples of handling account and lockout errors.

Based on [Home Assistant Core 2026.12.2](https://github.com/home-assistant/core/tree/2026.12.2/homeassistant/components/tplink) (Apache-2.0) and [python-kasa 0.13.0](https://github.com/python-kasa/python-kasa) (GPL-3.0-or-later), with the TPAP runtime changes by [ZeliardM and contributors in PR #1592](https://github.com/python-kasa/python-kasa/pull/1592). The bundled library uses private imports so other integrations can keep using stock python-kasa. The combined distribution is provided under [GPL-3.0-or-later](LICENSE). See [notices](custom_components/tplink/NOTICE.txt) and the [Home Assistant license](custom_components/tplink/LICENSE-HA.md).

This is an independent community build. Prefer the built-in integration once it supports your firmware.
