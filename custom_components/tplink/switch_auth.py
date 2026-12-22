"""Handle Kasa switches that advertise AES but reject the initial handshake."""

from dataclasses import replace

from .kasa import Device, DeviceConfig
from .kasa.deviceconfig import DeviceEncryptionType, DeviceFamily, TpapParameters
from .kasa.exceptions import DeviceError, OwnerMismatchError, SmartErrorCode
from .kasa.transports.aestransport import AesHandshakeError


def keep_switch_login(saved: dict | None, announced: DeviceConfig) -> bool:
    """An AES discovery packet alone cannot invalidate a working switch login."""
    conn = announced.connection_type
    return bool(
        saved
        and saved.get("device_family") == DeviceFamily.SmartKasaSwitch.value
        and saved.get("encryption_type") == DeviceEncryptionType.Tpap.value
        and not saved.get("https")
        and conn.device_family is DeviceFamily.SmartKasaSwitch
        and conn.encryption_type is DeviceEncryptionType.Aes
        and not conn.https
    )


def login_error(exc: Exception, default: str) -> str:
    """Provide actionable form errors only when the device identified the cause."""
    if isinstance(exc, OwnerMismatchError):
        return "tpap_wrong_owner"
    if isinstance(exc, DeviceError) and exc.error_code is SmartErrorCode.DEVICE_BLOCKED:
        return "tpap_locked"
    return default


async def async_connect(config: DeviceConfig, discovered: Device | None = None) -> Device:
    """Try normal setup first. Never retry a password rejection or a command."""
    try:
        if discovered is None:
            return await Device.connect(config=config)
        await discovered.update()
        return discovered
    except AesHandshakeError as err:
        conn = config.connection_type
        if (
            err.error_code is not SmartErrorCode.TRANSPORT_UNKNOWN_CREDENTIALS_ERROR
            or conn.device_family is not DeviceFamily.SmartKasaSwitch
            or conn.encryption_type is not DeviceEncryptionType.Aes
            or conn.https
            or not config.credentials
            or not config.credentials.password
        ):
            raise

    # Device.connect closes its failed protocol. Discovery owns its own protocol.
    if discovered is not None:
        await discovered.disconnect()

    # HS200/HS210 firmware 1.4.0 may omit TPAP details with compatibility on.
    # See home-assistant/core#196390. PAKE 2 uses the owning account password.
    fallback = replace(
        conn,
        encryption_type=DeviceEncryptionType.Tpap,
        tpap=TpapParameters(tls=0, port=conn.http_port or 80, pake=[2]),
    )
    return await Device.connect(
        config=replace(config, connection_type=fallback, aes_keys=None, credentials_hash=None)
    )
