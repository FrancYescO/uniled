"""Exercise both SPTech drivers without opening physical connections."""

import sys
from pathlib import Path
from types import ModuleType, MappingProxyType
from unittest.mock import AsyncMock

from bleak.backends.device import BLEDevice
import pytest

package = ModuleType("custom_components.uniled")
package.__path__ = [str(Path(__file__).parents[1] / "custom_components" / "uniled")]
sys.modules["custom_components.uniled"] = package

import custom_components.uniled.lib.hybrid as hybrid
from custom_components.uniled.lib.ble.device import UniledBleDevice
from custom_components.uniled.lib.const import ATTR_UL_POWER
from custom_components.uniled.lib.net.device import UniledNetDevice

MAC = "AA:BB:CC:DD:EE:FF"


@pytest.fixture
async def drivers():
    net = UniledNetDevice(
        {
            "transport": "net",
            "model_name": "SP530E",
            "model_code": 0x4E,
            "mac_address": MAC.lower(),
            "local_name": "Strip",
            "ip_address": "192.0.2.1",
        }
    )
    ble = UniledBleDevice({}, BLEDevice(MAC, "Strip", {}), model_name="SP530E")
    for driver in (net, ble):
        driver.update = AsyncMock(return_value=True)
        driver.send = AsyncMock(return_value=True)
        driver.stop = AsyncMock()
        driver.master.context = driver.model.configs[0x86]
        driver.master.status.replace({ATTR_UL_POWER: False})
    return net, ble


def make_device(drivers, preference):
    net, ble = drivers
    return hybrid.HybridDevice(
        net, lambda: ble, MappingProxyType({hybrid.CONF_PREFERENCE: preference})
    )


@pytest.mark.parametrize("preferred", ["net", "ble"])
async def test_switch_and_recover(drivers, preferred, monkeypatch):
    net, ble = drivers
    main, backup = drivers if preferred == "net" else (ble, net)
    device = make_device(drivers, preferred)
    channel = device.master
    monkeypatch.setattr(hybrid, "monotonic", lambda: 10)
    main.update.side_effect = [TimeoutError(), True]
    assert await device.update()
    assert device.active_transport == backup.transport
    assert await device.async_set_state(channel, ATTR_UL_POWER, True)
    main.send.assert_not_awaited()
    packet = backup.send.await_args.args[0]
    assert packet == backup.model.build_onoff_command(backup, channel, True)
    assert packet != main.model.build_onoff_command(main, channel, True)
    assert await device.update()
    main.update.assert_awaited_once()
    monkeypatch.setattr(hybrid, "monotonic", lambda: 71)
    main.master.status.replace({ATTR_UL_POWER: True})
    assert await device.update()
    assert device.master is channel and channel.is_on
    assert device.active_transport == preferred
    await device.shutdown()
    net.stop.assert_awaited_once()
    # Failed BLE sessions are closed before reconnecting through a fresh proxy.
    assert ble.stop.await_count == (2 if preferred == "ble" else 1)


async def test_no_write_replay(drivers):
    net, ble = drivers
    device = make_device(drivers, "ble")
    assert await device.update()
    ble.send.return_value = False
    assert not await device.async_set_state(device.master, ATTR_UL_POWER, True)
    net.send.assert_not_awaited()
    net.update.return_value = ble.update.return_value = False
    assert not await device.update()
    assert not device.available
    assert not await device.async_set_state(device.master, ATTR_UL_POWER, False)
    ble.send.assert_awaited_once()


async def test_wrong_address(drivers):
    net, ble = drivers
    ble._ble_device = BLEDevice("11:22:33:44:55:66", "Other", {})
    device = make_device(drivers, "ble")
    assert await device.update()
    ble.update.assert_not_awaited()
    assert device.active_transport == "net"


async def test_invalid_ble_state(drivers):
    net, ble = drivers
    ble.master.status.replace({})
    device = make_device(drivers, "ble")
    assert await device.update()
    assert device.active_transport == "net"
    assert device.master.has(ATTR_UL_POWER)
