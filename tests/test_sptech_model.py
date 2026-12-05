"""Tests for SPTech status decoding."""

import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

# Avoid executing the integration package setup while importing protocol modules.
package = ModuleType("custom_components.uniled")
package.__path__ = [str(Path(__file__).parents[1] / "custom_components" / "uniled")]
sys.modules["custom_components.uniled"] = package

from custom_components.uniled.lib.channel import UniledChannel  # noqa: E402
from custom_components.uniled.lib.const import (  # noqa: E402
    ATTR_HA_BRIGHTNESS,
    ATTR_HA_COLOR_MODE,
    ATTR_HA_RGBW_COLOR,
    ATTR_HA_SUPPORTED_COLOR_MODES,
    ATTR_UL_COEXISTENCE,
    ATTR_UL_INFO_FIRMWARE,
    ATTR_UL_IP_ADDRESS,
    ATTR_UL_POWER,
    ATTR_UL_WIFI_SSID,
    COLOR_MODE_BRIGHTNESS,
    COLOR_MODE_RGB,
)
from custom_components.uniled.lib.features import LightTypeFeature  # noqa: E402
from custom_components.uniled.lib.net.sp53x_54xe import SP5XXE  # noqa: E402
from custom_components.uniled.lib.sptech_conf import (  # noqa: E402
    CFG_82,
    CFG_86,
    CFG_88,
)
from custom_components.uniled.lib.sptech_model import SPTechModel  # noqa: E402


def _decode_static_status(config, coexistence: bool = False) -> UniledChannel:
    """Decode a representative static-mode status for a light config."""
    # Chip ordering is unrelated to color-mode decoding and is implemented by
    # the transport model mixed into SPTechModel on real devices.
    config.order = None
    channel = UniledChannel(0)
    channel.context = config
    if coexistence:
        channel.set(ATTR_UL_COEXISTENCE, True)
    device = SimpleNamespace(name="SP630E", master=channel)
    mode = (
        SPTechModel.MODE_STATIC_COLOR
        if config.hue
        else SPTechModel.MODE_STATIC_WHITE
    )
    payload = bytearray(
        [
            0,  # Unknown
            1,  # Power
            0,  # Effect loop
            0,  # Chip order
            mode,
            1,  # Solid effect
            1,  # Effect play
            128,  # Color brightness
            96,  # White brightness
            255,
            0,
            0,  # Static RGB
            0,
            0,  # Static CCT
            1,  # Speed
            1,  # Length
            0,  # Direction
            1,  # Audio sensitivity
            0,  # Audio input
            255,
            0,
            0,  # Effect RGB
            0,
            0,  # Effect CCT
            0,  # DIY solid mode
            0,  # DIY solid slot count
        ]
    )

    SPTechModel().decode_chunk_2(device, 2, payload)
    return channel


def test_spi_rgb_static_mode_only_advertises_rgb() -> None:
    """SPI RGB must not combine RGB with HA's brightness-only color mode."""
    channel = _decode_static_status(CFG_86())

    assert channel.get(ATTR_HA_SUPPORTED_COLOR_MODES) == {COLOR_MODE_RGB}
    assert channel.get(ATTR_HA_COLOR_MODE) == COLOR_MODE_RGB


def test_spi_single_color_static_mode_advertises_brightness() -> None:
    """Brightness-only SPI strips retain their supported color mode."""
    channel = _decode_static_status(CFG_82())

    assert channel.get(ATTR_HA_SUPPORTED_COLOR_MODES) == {COLOR_MODE_BRIGHTNESS}
    assert channel.get(ATTR_HA_COLOR_MODE) == COLOR_MODE_BRIGHTNESS


def test_spi_rgbw_static_mode_with_coexistence_decodes_rgbw() -> None:
    """SPI RGBW with coexistence must decode static color as an RGBW tuple."""
    channel = _decode_static_status(CFG_88(), coexistence=True)

    assert channel.get(ATTR_HA_RGBW_COLOR) == (255, 0, 0, 96)
    assert channel.get(ATTR_HA_BRIGHTNESS) == 128


def test_sp541e_network_model_signature() -> None:
    """SP541E resolves to its single-color PWM configuration."""
    proxy = SP5XXE()

    model = proxy.match_model_code(0x5C)
    named_model = proxy.match_model_name("SP541E")

    assert model is not None
    assert named_model is not None
    assert model.model_name == "SP541E"
    assert named_model.model_code == 0x5C
    assert set(model.configs) == {0x01}
    assert model.match_light_type_config(0x01) is model.configs[0x01]
    assert model.configs[0x01].name == "1 CH PWM - Single Color"


def test_sp54ae_network_model_signature() -> None:
    """SP54AE is identified by its network model code and RGBCCT configs."""
    proxy = SP5XXE()

    model = proxy.match_model_code(0x65)
    named_model = proxy.match_model_name("SP54AE")

    assert model is not None
    assert named_model is not None
    assert model.model_name == "SP54AE"
    assert named_model.model_code == 0x65
    assert set(model.configs) == {0x0B, 0x0E}
    assert all(
        config.spi and config.hue and config.cct
        for config in model.configs.values()
    )
    assert all(
        len(config.effects[model.MODE_SOUND_COLOR]) == 5
        and model.MODE_CUSTOM_GRADIENT in config.effects
        for config in model.configs.values()
    )


def test_sp531e_network_model_signature() -> None:
    """SP531E (0x4F) resolves to its single-color PWM configuration over NET."""
    net_model = SP5XXE().match_model_code(0x4F)
    named_net_model = SP5XXE().match_model_name("SP531E")

    assert net_model is not None
    assert named_net_model is not None
    assert net_model.model_name == "SP531E"
    assert named_net_model.model_code == 0x4F
    assert set(net_model.configs) == {0x01}
    assert net_model.match_light_type_config(0x01) is net_model.configs[0x01]
    assert net_model.configs[0x01].name == "1 CH PWM - Single Color"


def test_sp531e_v3_0_11_status_decode(caplog) -> None:
    """Captured V3.0.11 SP531E (0x4F) network payload decodes cleanly without LightTypeFeature."""
    model = SP5XXE().match_model_code(0x4F)
    assert model is not None

    channel = UniledChannel(0)
    device = SimpleNamespace(name="SP531E", master=channel)

    chunk_1 = bytes.fromhex("002056332e302e313120010303003c0001")
    chunk_3 = bytes.fromhex(
        "010100010078020101ff31ff0000ffff0a3c011000ff0000ffff010e06ff0000"
        "0600ff00060000ff000000000000000000000000000000000000000000000000"
        "0000000000000000000000000000000000000000000000010400ff00005556d5"
        "00aa0000ffffd5002b03040104020403"
    )
    chunk_4 = bytes.fromhex("00000000000000")
    ssid = b"TestSSID"
    ip = b"192.0.2.10"
    chunk_6 = (
        b"\x00\x02"
        + bytes([len(ssid)])
        + ssid
        + bytes([len(ip)])
        + ip
        + b"\x00\x00"
    )
    chunk_7 = bytes.fromhex("00")
    chunk_10 = bytes.fromhex(
        "01002056332e302e31312004010303003c078000000000000000"
    )

    payload = bytearray([0x01])
    for ctype, cdata in (
        (1, chunk_1),
        (3, chunk_3),
        (4, chunk_4),
        (6, chunk_6),
        (7, chunk_7),
        (10, chunk_10),
    ):
        payload.append(ctype)
        payload.extend(len(cdata).to_bytes(2, "big"))
        payload.extend(cdata)

    assert model.decode_response_payload(device, bytearray(), bytearray(), payload) is True
    assert "Exception decoding" not in caplog.text
    assert channel.get(ATTR_UL_INFO_FIRMWARE) == "V3.0.11 "
    assert channel.get(ATTR_UL_POWER) is True
    assert channel.get(ATTR_HA_BRIGHTNESS) == 0x31
    assert channel.get(ATTR_HA_COLOR_MODE) == COLOR_MODE_BRIGHTNESS
    assert channel.get(ATTR_HA_SUPPORTED_COLOR_MODES) == {COLOR_MODE_BRIGHTNESS}
    assert channel.get(ATTR_UL_WIFI_SSID) == "TestSSID"
    assert channel.get(ATTR_UL_IP_ADDRESS) == "192.0.2.10"
    assert not any(isinstance(f, LightTypeFeature) for f in channel.features)
