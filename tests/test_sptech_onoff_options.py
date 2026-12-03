"""SPTech on/off options are stored by name, like the lists offered for them."""

import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

package = ModuleType("custom_components.uniled")
package.__path__ = [str(Path(__file__).parents[1] / "custom_components" / "uniled")]
sys.modules["custom_components.uniled"] = package

from custom_components.uniled.lib.ble.sp63x_64xe import SP6XXE  # noqa: E402
from custom_components.uniled.lib.channel import UniledChannel  # noqa: E402
from custom_components.uniled.lib.const import (  # noqa: E402
    ATTR_UL_ON_POWER,
    ATTR_UL_ONOFF_EFFECT,
    ATTR_UL_ONOFF_PIXELS,
    ATTR_UL_ONOFF_SPEED,
)


def _decode_settings(effect: int, speed: int, on_power: int):
    """Decode a settings chunk of an SP630E set to SPI - RGBW."""
    model = SP6XXE().match_model_name("SP630E")
    light_type = next(
        code for code, cfg in model.configs.items() if cfg.name == "SPI - RGBW"
    )
    channel = UniledChannel(0)
    device = SimpleNamespace(name="SP630E", master=channel)
    payload = bytearray(
        [0, 0]  # Unknown
        + list(b"V4.0.27 ")  # Firmware
        + [
            light_type,
            effect,  # On/off effect
            speed,  # On/off speed
            0,
            144,  # On/off pixels
            1,  # Coexistence
            on_power,  # Power on state
        ]
    )
    model.decode_chunk_1(device, 1, payload)
    return model, device, channel


def test_onoff_options_are_decoded_as_names() -> None:
    """The stored values must be among the options offered for them."""
    model, device, channel = _decode_settings(effect=3, speed=3, on_power=2)

    assert channel.get(ATTR_UL_ONOFF_EFFECT) == "Gradient"
    assert channel.get(ATTR_UL_ONOFF_SPEED) == "Fast"
    assert channel.get(ATTR_UL_ON_POWER) == "Last state"
    assert channel.get(ATTR_UL_ONOFF_PIXELS) == 144

    assert channel.get(ATTR_UL_ONOFF_EFFECT) in model.fetch_onoff_effect_list(
        device, channel
    )
    assert channel.get(ATTR_UL_ONOFF_SPEED) in model.fetch_onoff_speed_list(
        device, channel
    )
    assert channel.get(ATTR_UL_ON_POWER) in model.fetch_on_power_list(device, channel)


def test_changing_one_onoff_option_keeps_the_others() -> None:
    """Commands that resend effect and speed must use the device's values."""
    model, _, channel = _decode_settings(effect=3, speed=3, on_power=2)

    assert model.fetch_onoff_effect_code(channel) == 3
    assert model.fetch_onoff_speed_code(channel) == 3
