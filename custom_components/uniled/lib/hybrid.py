"""Opt-in failover for single-channel SPTech network controllers."""

import asyncio
from collections.abc import Callable, Mapping
import logging
from time import monotonic
from typing import Any

from .channel import UniledChannel
from .const import ATTR_UL_POWER, UNILED_TRANSPORT_BLE, UNILED_TRANSPORT_NET
from .device import UniledDevice

_LOGGER = logging.getLogger(__name__)
CONF_PREFERENCE = "transport_preference"
WIFI_ONLY = "wifi_only"
HYBRID_MODELS = frozenset({"SP530E", "SP538E", "SP548E", "SP539E", "SP549E"})
PROBE_INTERVAL = 60


class HybridDevice(UniledDevice):
    """Keep the original network identity and a stable channel for HA entities."""

    def __init__(
        self,
        network: UniledDevice,
        find_ble: Callable[[], UniledDevice | None],
        options: Mapping[str, Any],
    ) -> None:
        self._net = network
        super().__init__(options)
        self._model = network.model
        self._create_channels()
        self._find_ble = find_ble
        self._ble: UniledDevice | None = None
        self._active: UniledDevice | None = None
        self._preferred = options[CONF_PREFERENCE]
        self._probe_at = 0.0
        self._lock = asyncio.Lock()

    @property
    def transport(self) -> str:
        return UNILED_TRANSPORT_NET

    @property
    def name(self) -> str:
        return self._net.name

    @property
    def address(self) -> str:
        return self._net.address

    @property
    def available(self) -> bool:
        return self._active is not None

    @property
    def active_transport(self) -> str | None:
        return self._active.transport if self._active else None

    def _driver(self, transport: str) -> UniledDevice | None:
        if transport == UNILED_TRANSPORT_NET:
            return self._net
        if self._ble is None:
            candidate = self._find_ble()
            if (
                candidate is None
                or not candidate.model
                or candidate.model_name != self.model_name
                or not candidate.address
                or self.format_mac(candidate.address) != self.format_mac(self.address)
            ):
                return None
            self._ble = candidate
        return self._ble

    async def _release_ble(self) -> None:
        """Release the adapter and resolve a fresh proxy on the next attempt."""
        if self._ble:
            try:
                await self._ble.stop()
            except Exception:
                _LOGGER.warning("%s: BLE disconnect failed", self.name, exc_info=True)
            else:
                self._ble = None

    async def update(self, retry: int | None = None) -> bool:
        """Only read-only status requests may cross transports on failure."""
        async with self._lock:
            order = [UNILED_TRANSPORT_NET, UNILED_TRANSPORT_BLE]
            first = self._preferred
            if self._active and monotonic() < self._probe_at:
                first = self.active_transport
            if first == UNILED_TRANSPORT_BLE:
                order.reverse()
            for transport in order:
                try:
                    driver = self._driver(transport)
                    valid = (
                        driver is not None
                        and await driver.update(retry)
                        and driver.master.has(ATTR_UL_POWER)
                        and getattr(driver.master, "context", None) is not None
                    )
                except Exception:
                    _LOGGER.warning(
                        "%s: %s status failed", self.name, transport, exc_info=True
                    )
                    valid = False
                if valid:
                    if transport == UNILED_TRANSPORT_NET:
                        await self._release_ble()
                    if self._active is not driver:
                        _LOGGER.info("%s: using %s", self.name, transport)
                    self._active = driver
                    self.master.context = driver.master.context
                    self.master.features = driver.master.features
                    self.master.status.replace(driver.master.status.dump(), True)
                    self._fire_callbacks()
                    return True
                if transport == UNILED_TRANSPORT_BLE:
                    await self._release_ble()
                if transport == self._preferred:
                    self._probe_at = monotonic() + PROBE_INTERVAL
            self._active = None
            return False

    async def _write(self, method: str, *args, **kwargs) -> bool:
        # Let the active driver encode its own packets. Never replay a write.
        async with self._lock:
            if not self._active:
                return False
            previous = self.master.status.dump().copy()
            success = False
            try:
                success = await getattr(self._active, method)(
                    self.master, *args, **kwargs
                )
                return success
            finally:
                if not success:
                    self.master.status.replace(previous, True)

    async def async_set_state(
        self, channel: UniledChannel, attr: str, state: Any
    ) -> bool:
        return await self._write("async_set_state", attr, state)

    async def async_set_multi_state(self, channel: UniledChannel, **kwargs) -> bool:
        return await self._write("async_set_multi_state", **kwargs)

    async def async_send_audio_spectrum(
        self, channel: UniledChannel, spectrum: list[int]
    ) -> bool:
        return await self._write("async_send_audio_spectrum", spectrum)

    async def stop(self) -> None:
        async with self._lock:
            self._active = None
            try:
                await self._net.stop()
            finally:
                await self._release_ble()
