# Hisense Smart Devices (HisenseHA)
![Hisense](hisense-electronics.png)


[简体中文](README_zh-Hans.md)

Home Assistant custom integration for **Hisense** smart devices. This fork adds gas water heaters to the existing support for storage water heaters, air conditioners, washing machines, dryers, and refrigerators.

## Requirements

- **Home Assistant** 2025.6 or newer (for older cores, see [releases](https://github.com/manymuch/HisenseHA/releases)).
- A **Hisense account** that can sign in to the official mobile app (same username and password).
- Devices must already be paired in the app and belong to a **home**.

## Install the integration

### Option A: HACS

[![Open your Home Assistant instance and add this repository in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=alex689&repository=HisenseHA&category=integration)

Click the button above, or manually:

1. Open **HACS** in Home Assistant.
2. Go to **Integrations** → menu (⋮) → **Custom repositories**.
3. Add repository `https://github.com/alex689/HisenseHA`, category **Integration**.
4. On the **Hisense Smart Devices** card, click **Download**.
5. **Restart** Home Assistant when prompted.

### Option B: Manual install

1. Extract the [fork's main branch archive](https://github.com/alex689/HisenseHA/archive/refs/heads/main.zip) and copy its `custom_components/hisense` directory into `config/custom_components/`.

2. **Restart** Home Assistant.

## Add devices

1. Go to **Settings** → **Devices & services** → **Add integration**.
2. Search for **Hisense Smart Devices** (or **Hisense**) and select it.
3. Enter your **Hisense app username and password** (wrong credentials will show an authentication error).
4. Choose the **home** that contains your device.
5. Select one or more **devices**, then finish the wizard.

The central-system room temperature controller (`hitachiRoomTemperatureController`) exposes a read-only room temperature sensor and uses its Hisense app nickname when available.

## Water heaters

Select **China (HisenseHA)** and the home that contains the heater. The integration creates a `water_heater` entity.

- **Storage water heaters** use the upstream implementation. Upstream tested the ES50-C301i with power control, water temperature, a 30–75 °C setpoint, and four operation modes. [Upstream implementation](https://github.com/manymuch/HisenseHA/pull/40)
  Selecting **即时加热** (Instant heating) in Home Assistant starts a storage heater from standby. The integration uses the product's AIHome mode codes when available.
  On models that report these features, **Heating tank** selects single- or dual-tank heating, and **Available hot water** shows the percentage reported by the device.
  On the **DC60-S7**, find both entities on the heater's device page. Turn on the heater before changing **Heating tank**.
  **DC60-S7** supports a daily reservation on the heater. Set **Reserved water use time** and **Reserved water temperature**, then power on the heater and enable **Heating reservation**. Changes made with the reservation off are saved in Home Assistant and sent together when it is enabled. The reservation uses the same temperature setpoint as the heater.
- **Gas water heaters** use the product's AIHome function definitions to enable power and temperature controls and set the permitted range and step. The entity shows the current water temperature when the device reports it. Switch the heater on before adjusting the setpoint in Home Assistant.

Gas heater support was checked against the Hisense AIHome Android app (7.0.14.6) and simulated AIHome responses. Live operation on a gas heater still needs verification.

## European HiSmart Life accounts

During setup, choose **Europe (HiSmart Life / Ayla)** for an account used by the
European HiSmart Life Android app. This uses Ayla's European user and device
services rather than the Chinese AIHome API. The default **China (HisenseHA)**
choice and existing entries without a region keep their original behavior.

European support currently requires the exact **Smart-1-110** split-unit profile.
This profile was confirmed on a Hisense TQ35XE0CG. Other profiles, portable units,
refrigerators, washers and dryers are not enabled through the European backend.
The European flow selects devices directly, without the AIHome home-selection step.

The European climate entity provides power, cool/heat/dry/fan-only/auto modes,
16–32 °C setpoints in whole degrees, room temperature and seven fan settings
(auto, quiet, super-low, low, medium, high and super-high). A separate switch
controls the display. Swing, timers and auxiliary heating are not exposed.
State is read from the cloud every 5 minutes, and **Force refresh** reads it
immediately (for example after changes made in the app or with the remote). Cloud acceptance of a command is not physical confirmation.

The password is used only during European setup or reauthentication and is not
stored in the entry. Access and refresh tokens are stored in Home Assistant's
normal local config-entry storage and refreshed automatically. An expired login
opens a European reauthentication flow that checks the configured devices belong
to the account. Do not share credentials, config-entry storage or HTTP debug logs.

European login, device discovery, property reads and Home Assistant entry loading
were checked on a real account. Physical controls and live token renewal still
need field validation. Before enabling automations, compare the entity state with
the mobile app, then test and restore the display or one setting while observing
the appliance. Installing the integration does not send setting commands.

## Status sync

This integration talks to the **Hisense AIHome cloud**. Device state is read during setup, after entity actions, and when you press **Force refresh**. Refrigerators and water heaters also refresh once per minute.

Each device exposes one **Diagnostic** button, **Force refresh**, which requests the current state once from the Hisense AIHome cloud. Each press causes a real cloud request; do not automate it as frequent polling.

If you need **real-time status update**, we recommend pairing the same Hisense device with **Mi Home** as well, then in Home Assistant use [Xiaomi Miot](https://github.com/al-one/hass-xiaomi-miot) or [Xiaomi Home](https://github.com/xiaomi/ha_xiaomi_home) to observe Mi Home state changes, and an **automation** that triggers this integration’s **Force refresh** button for the matching device when the Xiaomi entity changes, to sync Hisense entities indirectly.
