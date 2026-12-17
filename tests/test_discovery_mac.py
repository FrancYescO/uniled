"""Discovery must recognize a controller across Wi-Fi and Bluetooth."""

import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import pytest

# These hardware integrations are not needed to exercise UniLED's config flow.
with patch.dict(
    sys.modules,
    {
        "homeassistant.components.usb": Mock(),
        "homeassistant.components.dhcp": Mock(),
    },
):
    from custom_components.uniled import config_flow as cf

MAC = "AA:BB:CC:DD:EE:FF"


@pytest.fixture
def handler():
    flow = cf.UniledConfigFlowHandler()
    flow.hass = Mock()
    flow.async_set_unique_id = AsyncMock()
    return flow


@pytest.fixture
def advertisement(monkeypatch):
    monkeypatch.setattr(cf.ZenggeManager, "mesh_uuid_unique", lambda *_: (None, None))
    monkeypatch.setattr(cf.UniledBleDevice, "match_known_device", lambda *_: True)
    return SimpleNamespace(address=MAC, device=Mock(), advertisement=Mock())


async def test_ble_skips_legacy_wifi(handler, advertisement):
    """Old Wi-Fi IDs stay lowercase even when BLE advertises uppercase."""
    entry = SimpleNamespace(unique_id=MAC.lower())
    handler.hass.config_entries.async_entries.return_value = [entry]
    with pytest.raises(cf.AbortFlow, match="already_configured"):
        await handler.async_step_bluetooth(advertisement)
    assert entry.unique_id == MAC.lower()


@pytest.mark.parametrize("existing_mac", [MAC, MAC.lower()])
async def test_wifi_skips_existing_ble(handler, existing_mac):
    """A matching BLE entry must not produce a MAC mismatch."""
    handler.hass.config_entries.async_entries.return_value = [
        SimpleNamespace(
            unique_id=existing_mac,
            source="user",
            data={cf.CONF_TRANSPORT: cf.UNILED_TRANSPORT_BLE},
        )
    ]
    handler._discovered_device = {
        cf.ATTR_UL_MAC_ADDRESS: MAC.lower(),
        cf.ATTR_UL_IP_ADDRESS: "192.0.2.1",
        cf.ATTR_UL_MODEL_CODE: 1,
        cf.ATTR_UL_TRANSPORT: cf.UNILED_TRANSPORT_NET,
    }
    with pytest.raises(cf.AbortFlow, match="already_configured"):
        await handler._async_network_discovery()
    handler.async_set_unique_id.assert_awaited_once_with(MAC)


async def test_scan_prefers_wifi(handler, advertisement, monkeypatch):
    """Show one choice when an unconfigured controller advertises both ways."""
    handler.hass.config_entries.async_entries.return_value = []
    network = {
        cf.ATTR_UL_MAC_ADDRESS: MAC.lower(),
        cf.ATTR_UL_IP_ADDRESS: "192.0.2.1",
        cf.ATTR_UL_LOCAL_NAME: "Strip",
    }
    monkeypatch.setattr(cf, "async_discover_devices", AsyncMock(return_value=[network]))
    monkeypatch.setattr(cf, "async_discovered_service_info", lambda _: [advertisement])
    handler.async_show_form = Mock()
    await handler.async_step_discover()
    assert handler._discovered_net_devices == {MAC.lower(): network}
    assert not handler._discovered_ble_devices


@pytest.mark.parametrize(
    "model,transport,enabled",
    [("SP530E", "net", True), ("SP530E", "ble", False), ("SP531E", "net", False)],
)
async def test_connection_options(model, transport, enabled):
    """Offer failover only on supported network entries and keep it opt-in."""
    with patch.object(cf.flow, "report_usage"):
        flow = cf.UniledOptionsFlowHandler(SimpleNamespace(options={}))
    flow.coordinator = SimpleNamespace(
        device=SimpleNamespace(model_name=model, transport=transport)
    )
    flow.async_show_form = Mock()
    await flow.async_step_tune_comms()
    schema = flow.async_show_form.call_args.kwargs["data_schema"]
    assert (cf.CONF_PREFERENCE in schema({})) == enabled
    if enabled:
        assert schema({})[cf.CONF_PREFERENCE] == cf.WIFI_ONLY
        assert schema({cf.CONF_PREFERENCE: "ble"})[cf.CONF_PREFERENCE] == "ble"
