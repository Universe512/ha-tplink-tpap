"""Bound TPAP login attempts across polls and replacement transports."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
import hmac
import math
import secrets
from time import monotonic
from weakref import WeakValueDictionary

from ..exceptions import (
    AuthenticationError,
    DeviceError,
    KasaException,
    LoginBackoff,
    SmartErrorCode,
)

REJECTION_SECONDS = 1800
MAX_DELAY = 3600
_KEY = secrets.token_bytes(32)


@dataclass(frozen=True)
class _Pause:
    until: float
    delay: int
    rejected: bool
    code: SmartErrorCode | None


# HA uses one asyncio event loop. Keep only failure metadata and opaque keys.
# Never cache exception objects (their tracebacks can hold credentials).
_pauses: dict[tuple[str, bytes], _Pause] = {}
_blocks: dict[str, float] = {}
_locks: WeakValueDictionary[str, asyncio.Lock] = WeakValueDictionary()


def _prune(now: float) -> None:
    for host, until in list(_blocks.items()):
        if until <= now:
            del _blocks[host]
    for key, pause in list(_pauses.items()):
        # Keep timeout history past the deadline to increase the next delay.
        if pause.until + (0 if pause.rejected else MAX_DELAY) <= now:
            del _pauses[key]


def block_device(host: str, minutes: int | None) -> None:
    """A device lock applies to all accounts, including a corrected password."""
    seconds = minutes * 60 if minutes and minutes > 0 else REJECTION_SECONDS
    _blocks[host] = max(_blocks.get(host, 0), monotonic() + seconds)


def check_block(host: str) -> None:
    """Honor a device lock even if another client has an existing session."""
    if host in _blocks and (remaining := _blocks[host] - monotonic()) > 0:
        raise DeviceError(
            f"Device blocked for {math.ceil(remaining)} seconds",
            error_code=SmartErrorCode.DEVICE_BLOCKED,
        )


@asynccontextmanager
async def login_guard(host: str, identity: str) -> AsyncIterator[None]:
    """Serialize the check and login, so concurrent clients cannot race a refusal."""
    key = (host, hmac.digest(_KEY, identity.encode(), "sha256"))
    del identity
    async with _locks.setdefault(host, asyncio.Lock()):
        now = monotonic()
        _prune(now)
        check_block(host)
        previous = _pauses.get(key)
        if previous and previous.until > now:
            seconds = math.ceil(previous.until - now)
            if previous.rejected:
                raise AuthenticationError(
                    f"Login rejected. Check credentials or wait {seconds} seconds.",
                    error_code=previous.code,
                )
            raise LoginBackoff(
                f"Login paused for {seconds} seconds after a connection failure",
                error_code=previous.code,
            )

        try:
            yield
        except AuthenticationError as exc:
            _pauses[key] = _Pause(
                monotonic() + REJECTION_SECONDS, REJECTION_SECONDS, True, exc.error_code
            )
            raise
        except (KasaException, TimeoutError, asyncio.CancelledError) as exc:
            code = getattr(exc, "error_code", None)
            if code is SmartErrorCode.DEVICE_BLOCKED:
                if host not in _blocks:
                    block_device(host, None)
                raise
            delay = min(2 * previous.delay, MAX_DELAY) if previous else 30
            _pauses[key] = _Pause(monotonic() + delay, delay, False, code)
            if isinstance(exc, asyncio.CancelledError):
                raise
            # Avoid lower-level connection retries as well as per-module retries.
            raise LoginBackoff(str(exc) or "TPAP login timed out", error_code=code) from exc
        else:
            _pauses.pop(key, None)
