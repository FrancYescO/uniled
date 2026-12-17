[![hacs_badge](https://img.shields.io/badge/HACS-Default-41BDF5.svg?style=for-the-badge)](https://github.com/hacs/integration)
[![GitHub Release][releases-shield]][releases]
[![GitHub Activity][commits-shield]][commits]
[![License][license-shield]][license]

# ![HA][ha-logo] UniLED - The Universal Light Controller

### UniLED supports the following range of BLE/WiFi LED controllers:

### 📱LED Chord
  - **SP107E** - SPI RGB(W) Controller

### 📱LED Hue
  - **SP110E** - SPI RGB(W) Controller

### 📱BanlanX
  - **SP601E** / **SP602E** / **SP608E** - Multi Channel SPI RGB Controllers
  - **SP661E** - Single Color PWM Controller (power, brightness, effects and speed)
  - **SP662E** - PWM CCT Controller
  - **SP611E** - SPI RGB Controller
  - **SP613E** - PWM RGB Controller
  - **SP614E** - PWM RGBW Controller
  - **SP6117** - SPI RGBW Controller
  - **SP620E** - USB SPI RGB Mini Controller
  - **SP621E** - Mini SPI RGB Controller
  - **SP623E** - Mini PWM RGB Controller
  - **SP624E** - Mini PWM RGBW Controller
  - **SP530E** / **SP630E** - PWM/SPI RGB, RGBW, RGBCCT Controller
  - **SP631E** / **SP641E** / **SP651E** - PWM Single Color Controllers
  - **SP632E** / **SP642E** / **SP652E** - PWM CCT Controllers
  - **SP633E** / **SP643E** / **SP653E** - PWM RGB Controllers
  - **SP634E** / **SP644E** / **SP654E** - PWM RGBW Controllers
  - **SP635E** / **SP645E** / **SP655E** - PWM RGBCCT Controllers
  - **SP636E** / **SP646E** / **SP656E** - SPI Single Color Controllers
  - **SP537E** / **SP637E** / **SP647E** / **SP657E** - SPI CCT Controllers
  - **SP538E** / **SP548E** / **SP638E** / **SP648E** / **SP658E** - SPI RGB Controllers
  - **SP539E** / **SP549E** / **SP639E** / **SP649E** / **SP659E** - SPI RGBW Controllers
  - **SP531E** / **SP541E** - PWM Single Color (Mono) WiFi Controllers
  - **SP54AE** / **SP63AE** / **SP64AE** / **SP65AE** - SPI RGBCCT Controllers
  - **SP63BE** / **SP64BE** - SPI RGB+1CH PWM Controllers
  - **SP63CE** / **SP64CE** - SPI RGB+2CH PWM Controllers

#### 💡Hints and Tips
1. For those devices that support "Effect Length", set the length to the number of LEDS.
  
#### 🧐 Notes:
1. These devices only support a single bluetooth connection at any one time. If you connect via the app, then HA will not be able to connect and visa versa, when HA is connected and controlling the device, you will not be able to connect to it via the app.
2. For those devices that support custom effects, such as the SP630E, UniLED only supports selecting the custom effect, you will have to disable the device in HA and use the android or IOS app to configure it first, then renable in HA.
3. HA will report certain entities, such as Effect Speed as being unavailable when the chosen effect does not support it, for example when using a solid effect, the effect speed will show as unavailable until a dynamic effect is selected. 

### 📱Hao Deng
#### **Basic** support for Hao Deng/Zengge BLE Mesh devices.
---

## 🚀 Installation

### HACS Automated Installation

You can install this component through [HACS](https://hacs.xyz/) to easily receive updates.

After installing HACS, visit the HACS _Integrations_ pane and add `https://github.com/FrancYescO/uniled` as an `Integration` by following [these instructions](https://hacs.xyz/docs/faq/custom_repositories/). You'll then be able to install it through the _Integrations_ pane.

### Manual Installation

1. Using the tool of choice open the directory (folder) for your HA configuration (where you find `configuration.yaml`).
2. If you do not have a `custom_components` directory (folder) there, you need to create it.
3. In the `custom_components` directory (folder) create a new folder called `uniled`.
4. Download _all_ the files from the `custom_components/uniled/` directory (folder) in this repository.
5. Place the files you downloaded in the new directory (folder) you created.
6. Restart Home Assistant
7. In the HA UI go to "Settings" -> "Devices & Services" -> "Integrations" click "+" and search for "Universal Light Controller"

### Experimental Player audio spectrum

Compatible BanlanX v2 music controllers can render a host-generated,
16-band audio spectrum while their audio input is set to **Player** and a
sound-reactive effect is selected. Call the `uniled.send_audio_spectrum`
action repeatedly at approximately 10 Hz:

```yaml
action: uniled.send_audio_spectrum
target:
  entity_id: light.your_uniled_controller
data:
  audio_spectrum: [0, 4, 12, 30, 64, 96, 128, 180, 220, 180, 128, 96, 64, 30, 12, 4]
```

The action accepts between one and sixteen byte values ordered from low to
high frequency. Missing bands are padded with zeroes. The audio capture and
frequency analysis must be performed by the calling application.

### ✍️ Adding Devices and Model Identification Issues

UniLED does it's best to identify the exact model through a number of different mechanisms, however
if you are having difficulty adding a device, especially where it fails to identify the model. Then,
first try using the applicable Android/IOS app and ensure the device name is set to match the devices
model then attempt adding the device into Home Assistant. If it still fails, enable debugging (see below) in Home Assistant, re-attempt adding the device, then open an issue attaching the debug log 
output to assist with further invetigation.

## Experimental Wi-Fi and Bluetooth failover

For SP530E, SP538E, SP548E, SP539E and SP549E controllers configured over Wi-Fi,
open **Configure → Tune Device Communications → Connection preference**.
Wi-Fi only is the default. Choose either Wi-Fi or Bluetooth as the preferred
connection to enable automatic failover. Bluetooth requires a connectable adapter
or proxy and an advertisement with the same MAC address and model.

If a status check fails, UniLED tries the other connection. After a minute on
backup it checks the preferred connection again at the next poll. Writes use
one connection. If a command fails, check the light's state before repeating it.
The existing device and entity IDs stay in place.

## 🪲 Debugging

SPTech controllers (including SP637E) retain their light controls when firmware
reports an unrecognized effect ID. The effect is shown as `Unknown`; static
brightness and color temperature remain available without changing effects in
the BanlanX app. Include debug logs when reporting an unknown effect so its
capabilities can be identified.

To debug the integration, add the following to your `configuration.yaml`

```yaml
logger:
  default: warning
  logs:
    custom_components.uniled: debug
```

## 🙋 Contributions are always welcomed!

If you want to contribute to UniLED, please read the [Contribution guidelines](CONTRIBUTING.md)

## 🎉 Acknowledgements
[SleepyNinja](https://github.com/SleepyNinja0o) for the great work deciphering and developing code for Zengge BLE Mesh devices and which has been used as a basis to implement support in UniLED.

***

[ha-logo]: docs/img/ha-logo-32x32.png
[releases-shield]: https://img.shields.io/github/v/release/FrancYescO/uniled?display_name=release&include_prereleases&style=for-the-badge
[releases]: https://github.com/FrancYescO/uniled/releases
[commits-shield]: https://img.shields.io/github/last-commit/FrancYescO/uniled?style=for-the-badge
[commits]: https://github.com/FrancYescO/uniled/commits/main
[license]: https://github.com/FrancYescO/uniled/blob/main/LICENSE
[license-shield]: https://img.shields.io/github/license/FrancYescO/uniled.svg?style=for-the-badge
