# enecess Home Assistant Integration

[Deutsch](README.de.md) • [Français](README.fr.md) • [Polski](README.pl.md) • [中文](README.zh-CN.md) • [Italiano](README.it.md)

This repository provides a Home Assistant (HA) custom integration for **enecess** brand products.

> **Home Assistant requirement:** Version **2025.12.5 or later**.

## Supported Devices

- **ecoMain**: local Modbus TCP (automatic discovery or manual setup) and enecess cloud.
- **ecoSolarMonitor** connects locally through its ecoMain. Select it from the list of sub-devices. See [optimizable power](#solar-power) for a comparison of estimated, baseline and actual power.
- **ecoPlug**: enecess cloud only. Select multiple plugs from one account and change the selection later in **Configure**.

Local ecoMain features by firmware version:

- **136–138**: active power and forward/reverse active energy.
- **139 or later**: adds nine measurement types and phase settings in **Channel Configuration**.
- **140 or later**: adds branch CT settings and support for ecoSolarMonitor and its PV settings.

Firmware below 136 does not support local connections; update with the official tools. Offline ecoSub or ecoSolarMonitor sensors become unavailable while other devices continue updating; your selections are kept. Reload the integration after a firmware update.

---

## Installation

**Home Assistant 2026.11 or later:** In **Settings → Marketplace → Browse**, find **enecess**, select **Install**, and follow any restart prompt ([official guide](https://www.home-assistant.io/integrations/marketplace/)).

> ![Home Assistant Marketplace: enecess under Available on the Browse tab](docs/images/ha-marketplace-search.jpg)

**Home Assistant 2026.10 or earlier:** This integration is included in the **HACS default repository list**. Search for **enecess** directly in HACS to install it.

### 1) Install HACS (if you haven’t yet)

Follow the official HACS usage guide:

- **Start using HACS**
  [👉Click to continue](https://hacs.xyz/docs/use/)

### 2) Download / Install the integration from HACS

1. Open **HACS** in Home Assistant.
2. Search for **enecess** and open the integration details.
3. Click **Download**.
4. When finished, **restart Home Assistant**:
    - Settings → System → Restart

> ![HACS: Search for the enecess integration](docs/images/hacs-integration-download-1.png)

---

> ![Home Assistant: Restart Home Assistant in the System menu](docs/images/ha-restart.jpg)

---

## Add the Integration in Home Assistant

On forms with **Action** or **Next Action**, choose an option and click **Submit**. In ecoMain menus, submit **Finish** when done.

There are two ways to start ecoMain setup:

### Way 1: From “Discovered” (zeroconf / mDNS)

The integration supports **zeroconf (mDNS)** discovery. With ecoMain powered on and on the same network as Home Assistant:

1. Open **Settings → Devices & services**.
2. Find the **enecess / ecoMain** card under **Discovered**.
3. Select **Add** on the card.
4. Check the detected serial number and IP address in **Confirm Device**, then select **Submit**.
5. Continue with [steps 3–5 of local setup](#local-setup).

> ![Home Assistant: Open Devices & services](docs/images/ha-add-integration-1.jpg)

---

> ![Home Assistant: Discovered ecoMain card with Add](docs/images/ecomain-solar-discovered.jpg)

---

> ![ecoMain: Confirm the serial number and IP address from the Discovered card](docs/images/ecomain-solar-local-confirm.jpg)

### Way 2: From “Add Integration” (manual start)

1. Open **Settings → Devices & services → Add Integration**.
2. Search for **enecess**. If Home Assistant lists discovered devices, choose **Set up another instance of enecess** to select the device type yourself.
3. Select the device type:
   - **ecoMain**: choose **Automatic Discovery (Local)**, **Manual Setup (Local)** or **Account Login (Cloud)**.
   - **ecoPlug**: go directly to cloud account login.

> ![Home Assistant: Search for enecess in Add Integration](docs/images/ha-add-integration-2.jpg)

---

> ![Home Assistant: Set up another instance of enecess](docs/images/ha-add-integration-3.jpg)

---

> ![enecess: Add Device with ecoMain selected](docs/images/select-device-type.jpg)

---

> ![ecoMain: Choose the local or cloud Add Method](docs/images/select-add-method.jpg)

---

## ecoMain Setup Methods

ecoMain supports **Automatic Discovery (Local)**, **Manual Setup (Local)** and **Account Login (Cloud)**. Automatic discovery can also start from a discovered ecoMain card.

<a id="local-setup"></a>

### A) Automatic Discovery (Local)

Use this when ecoMain and Home Assistant share a LAN that allows mDNS discovery.

1. Start from **Add Integration → enecess → ecoMain → Automatic Discovery (Local)**, or select **Add** on a discovered ecoMain card.
2. If a list appears, select your ecoMain by serial number and IP address, leave **Continue** selected and click **Submit**. On **Confirm Device**, check the details and submit the form.
3. In **Setup Device**, select any online ecoSub devices or **ecoSolarMonitor** you want to add. Set **Modbus Polling Interval** to **1, 5, 10, 30 or 60 seconds** (default **5 seconds**), then select **Continue**. You can set the interval even if no sub-devices are online.
4. In **Measurement Types**, select at least one reading across the **ecoSolarMonitor** (if selected) and **ecoMain / ecoSub** groups, then choose **Save**.
5. If needed, use **Extra Entities** to invert the sign of active power, take its absolute value or calculate sums and averages. Select **Finish** when done.

If the list is empty, submit **Retry** to scan again. Check that both devices share a subnet or VLAN and that your router allows multicast DNS (mDNS). You can also use **Manual Setup (Local)**.

> ![ecoMain: Automatic Discovery with a discovered device selected](docs/images/ecomain-select-discovered.jpg)

---

> ![ecoMain: Confirm the serial number and address after discovery or manual entry](docs/images/ecomain-local-confirm.jpg)

---

> ![Initial setup with ecoSub 1 and ecoSolarMonitor selected and a five-second polling interval](docs/images/ecomain-device-setup.jpg)

---

> ![ecoMain: Measurement Types with five ecoSolarMonitor measurement types selected by default](docs/images/ecomain-solar-measurements.jpg)

---

> ![ecoMain: Measurement Types with nine optional ecoSolarMonitor measurement types and a separate meter group](docs/images/ecomain-solar-measurements-daily.jpg)

---

> ![ecoMain: Extra Entities with Finish selected](docs/images/ecomain-solar-finish.jpg)

---

> ![Home Assistant: Name and assign ecoMain, ecoSub and ecoSolarMonitor to areas](docs/images/ecomain-solar-assign.jpg)

### B) Manual Setup (Local)

Use this if automatic discovery fails. Find ecoMain's **IP / hostname** in your router or device settings, and have the serial number from its label ready.

1. Select **ecoMain → Manual Setup (Local)**.
2. Enter **Master Serial Number** and **Address (IP or Hostname)**, then confirm the device details.
3. Follow [steps 3–5 of local setup](#local-setup) to select devices, the polling interval, measurements and optional extra entities.

Home Assistant must be able to reach the address through your network and firewall. Modbus TCP uses port **502**; you do not need to enter it in the UI. If connection fails, check the address, network cable and network access.

> ![ecoMain: Select Manual Setup (Local)](docs/images/ecomain-manual-input-1.jpg)

---

> ![ecoMain: Manual Setup with serial number and address fields](docs/images/ecomain-manual-input-2.jpg)

### C) Account Login (Cloud)

Use this to read ecoMain through **enecess cloud**. ecoMain must already be linked to your account in the **official enecess app (Android / iOS)**. Use the same username and password; this integration does not create an account.

1. Select **ecoMain → Account Login (Cloud)**, then enter the app's **Username** and **Password**.
2. Choose your device from **ecoMain Master**. On **Confirm Device**, check the serial number, select any ecoSub devices you want to add and submit **Continue**.
3. In **Measurement Types**, select at least one reading and choose **Save**. Add any **Extra Entities** you need, then submit **Finish**.

Cloud data updates about every **60 seconds**. The default local polling interval is **5 seconds**.

> ![ecoMain: Select Account Login (Cloud)](docs/images/ecomain-cloud-login-1.jpg)

---

> ![ecoMain: Account Login with username and password fields](docs/images/ecomain-cloud-login-2.jpg)

---

> ![ecoMain: Select a device from the ecoMain Master dropdown](docs/images/ecomain-cloud-master-select.jpg)

---

> ![ecoMain: Confirm Device with cloud ecoSub selection](docs/images/ecomain-cloud-slaves-select.jpg)

---

> ![ecoMain: Measurement Types with cloud active energy and power selected](docs/images/ecomain-measurement-types-cloud.jpg)

---

> ![ecoMain: Extra Entities with Finish selected](docs/images/ecomain-solar-finish.jpg)

---

> ![Home Assistant: Name and assign cloud ecoMain and ecoSub to areas](docs/images/ecomain-cloud-accomplish.jpg)

---

## ecoPlug Cloud Setup and Entities

ecoPlug supports **enecess cloud only**, without local setup or extra entity configuration.

1. Open **Settings → Devices & services → Add Integration** and select **enecess**. If Home Assistant lists discovered devices, choose **Set up another instance of enecess**.
2. Under **Device Type**, select **ecoPlug** and click **Submit**.
3. Enter your enecess app username and password. Leave **Continue** selected and click **Submit**.
4. Under **Select Plugs to Add**, check at least one plug. Each entry shows the serial number and the plug’s name, if set.
5. Select **Save**, then **Submit**. Home Assistant creates one ecoPlug entry for this account with all selected plugs.
6. To change the selection, open **Settings → Devices & services → enecess → Configure** for the ecoPlug entry. In **Adjust ecoPlug → Select Plugs to Keep**, keep at least one plug checked. Choose **Save**, then **Submit**. Unchecked plugs are removed from the integration.

> ![enecess: Add Device with ecoPlug selected](docs/images/ecoplug-select-device-type.jpg)

---

> ![ecoPlug: Account Login with username and password fields](docs/images/ecoplug-cloud-login.jpg)

---

> ![Desk lamp checked under Select Plugs to Add with Save selected](docs/images/ecoplug-select.jpg)

---

> ![Home Assistant: Name and assign ecoPlug to an area](docs/images/ecoplug-complete.jpg)

---

> ![ecoPlug: Open configuration from the integration entry](docs/images/ecoplug-options.jpg)

---

> ![Adjust ecoPlug with Desk lamp checked under Select Plugs to Keep](docs/images/ecoplug-selection-options.jpg)

Each selected plug provides:

- A **switch** to turn the plug on or off through the cloud.
- `power_rt`: active power in **W**.
- `energy_total`: cumulative active energy in **kWh**.

Data updates about every **60 seconds**. After a successful switch command, the target state appears immediately; subsequent cloud updates determine the current state.

> ![Desk lamp switched on with energy_total at 1.400 kWh and power_rt at 15.000 W](docs/images/ecoplug-entities.jpg)

---

## Configuration and Options

### Edit an Existing Entry

Open **Settings → Devices & services → enecess** and select the **Configure** gear beside the entry.

> ![Home Assistant: Configure gear next to the local ecoMain entry](docs/images/ecomain-integration-entry.jpg)

- For ecoMain, you can change the selected ecoSub devices, measurement types and extra entities. Local entries also offer installation settings and ecoSolarMonitor support on compatible firmware.
- For local ecoMain, choose **1, 5, 10, 30 or 60 seconds** under **Setup Device → Modbus Polling Interval**. The field shows the saved interval or **5 seconds** if none is saved. Choose **Finish** under **Next Action** to apply the change.
- For ecoPlug, change the selected plugs.
- To use a different device type, a different ecoMain or a different connection (local or cloud), add a new entry.

To add or adjust ecoSolarMonitor measurement types on an existing local entry:

1. In **Setup Device → Select Slaves to Add**, select **ecoSolarMonitor** and the ecoSub devices you want, then open **Measurement Types**.
2. Select at least one reading across **ecoSolarMonitor** and **ecoMain / ecoSub**. You may leave either group empty. Select **Save** and click **Submit**.
3. Open **Channel Configuration** or **ecoSolarMonitor Configuration** if needed. Return to the menu and select **Finish**.

> ![Modbus polling interval options in seconds](docs/images/ecomain-polling-interval.jpg)

### Measurement Types

Choose measurement types after adding devices. To change them later, click **Configure** for the entry. Under **Next Action**, select **Measurement Types** and click **Submit**.

- Select measurement types for **ecoSolarMonitor** and **ecoMain / ecoSub** separately. Keep at least one measurement type across the two groups; you can select only ecoSolarMonitor measurement types.
- Select **Save** and click **Submit**. Continue with other settings if needed. When you’re done, select **Finish** and click **Submit**.
- Before deselecting a device or reading, update any formulas that use it and remove any other dependent extra entities.
- To deselect ecoSolarMonitor or either of its power readings, first set [optimizable power](#solar-power) to **Off** and save. If you selected only solar readings, enable and save at least one **ecoMain / ecoSub** reading before deselecting the monitor.
- Only local ecoMain devices running firmware below 139 show a firmware upgrade hint on this page.

Local measurement types for ecoMain / ecoSub are listed below. For ecoSolarMonitor measurement types, see [ecoSolarMonitor](#solar-entities).

| Measurement type | Meaning | Selected by default |
| --- | --- | --- |
| Forward Active Energy | Cumulative active energy in the CT arrow direction (Wh) | Yes |
| Reverse Active Energy | Cumulative active energy against the CT arrow direction (Wh) | Yes |
| Forward Reactive Energy | Cumulative forward reactive energy (varh) | No |
| Reverse Reactive Energy | Cumulative reverse reactive energy (varh) | No |
| Apparent Energy | Apparent energy (VAh) | No |
| Active Power | Instantaneous active power (W) | Yes |
| Reactive Power | Reactive power (var) | No |
| Apparent Power | Apparent power (VA) | No |
| Voltage | Voltage (V) | No |
| Current | Current (A) | No |
| Power Factor | Ratio of active power to apparent power, without a unit | No |
| Frequency | Grid frequency (Hz), ecoMain only | No |

See the entity tables below for supported phases, totals and channels. For ecoMain, cloud mode offers only **Active Power** and **Active Energy (Accumulated And 1-Minute Increment)**, both selected by default. ecoPlug has fixed entities for the switch, active power and cumulative active energy.

<a id="solar-power"></a>

### ecoSolarMonitor Optimizable Power

Optimizable power is the shortfall in actual output, measured in watts. This feature defaults to **Off**. It requires a local ecoMain running firmware **140 or later** with **ecoSolarMonitor** selected.

**Baseline power** is the current power estimate adjusted using historical production data. It reflects the output you would normally expect from your system under current conditions.

| Calculation method | Optimizable power | Calibration |
| --- | --- | --- |
| **Direct Calculation** | Estimated power − actual power | No calibration or history required. |
| **Automatic Calibration** | Baseline power − actual power | Home Assistant tries to calibrate when you enable this method, when the integration loads and daily at **00:10** local time. With unchanged history settings, the result expires only after seven days without a successful update. |
| **Manual Calibration** | Baseline power − actual power | The result you accept stays in use until you replace it. It never expires. Baseline power still follows the live estimate. |

All three methods count negative actual power as **0 W**. Optimizable power is **0 W** when actual power reaches or exceeds the reference.

At 13:00, actual power is 4,200 W. The 6,000 W estimate gives **1,800 W** with Direct Calculation. With a baseline of 5,400 W, the green line ends at **1,200 W**. Its peak around 10:00 shows a brief dip in actual output.

> ![Dashboard comparing estimated, baseline, actual and optimizable power in watts](docs/images/ecomain-solar-power-comparison.jpg)

#### Configure the calculation

1. After setup, open **Configure** for the local ecoMain entry. Under **Measurement Types**, select **Estimated Power** and **Actual Power** for ecoSolarMonitor, then save.
2. Under **Next Action**, select **ecoSolarMonitor Optimizable Power** and click **Submit**. Under **Calculation Method**, select one of the three methods above.

> ![ecoSolarMonitor Optimizable Power selected under Next Action](docs/images/ecomain-configuration-actions.jpg)

---

> ![Direct Calculation selected with Current status still Off and history settings visible](docs/images/ecomain-solar-direct.jpg)

---

> ![Automatic Calibration selected while Current status still shows Off](docs/images/ecomain-solar-calibration.jpg)

If you just enabled the power readings, finish setup so Home Assistant can start recording them. You can use **Direct Calculation** while history builds up. A new calibration usually needs at least three days of usable production data.

**History Period** offers the system maximum and any shorter options from **3, 7 or 14 days**. Calibration uses paired five-minute statistics for estimated and actual power from before today in Home Assistant’s time zone.

Set **Start Time** to exclude earlier data. **Clear Start Time on Save** removes this limit. Changing the period or start time discards the automatic result and starts a new calibration. In manual mode, the change applies to the next run.

> ![History Period with 3 days, 7 days and the 10-day system maximum](docs/images/ecomain-solar-history-period.jpg)

#### Save settings or preview a manual calibration

- Choose **Save** and click **Submit** to keep your settings. Switching to **Manual Calibration** keeps a valid automatic result or restores the last manual result, if available. Keeping a result needs no history.
- To preview a result, choose **Manual Calibration**, select **Run Calibration** under **Action** and click **Submit**. You can run it before saving. The example shows the system maximum of **10 days**.

> ![Manual Calibration with a 10-day history period and Run Calibration selected](docs/images/ecomain-solar-calibration-save.jpg)

If there is no previous result, the preview shows only the new values. **Typical Error** is the median absolute difference between baseline and actual power. This separate **7-day** preview compares both results on the same **6 valid days**. The error is **60 W** for the current result and **12 W** for the new one. If baseline power drops sharply, check for shading or power limits.

> ![Calibration Result with baseline changes of −120 W, −60 W and +60 W and Use This Result selected](docs/images/ecomain-solar-calibration-result.jpg)

Select **Use This Result** to accept the preview or **Back** to revise the inputs, then click **Submit**. A failed run leaves the previous choice intact.

After **Save** or **Use This Result**, **Setup Device** opens with **Finish** selected. Click **Submit** to apply the change. **Cancel** leaves the active calibration unchanged.

> ![Finish selected in Setup Device](docs/images/ecomain-settings-finish.jpg)

#### Check the readings

Reopen the settings to see the active method. The automatic calibration below used **8 valid days out of 10**. Its **24 W** typical error covers a different period from the 7-day manual preview.

Changing photovoltaic settings or inverter channels through the integration sets **Start Time** to the time of the change. Automatic calibration starts again using the new data. Manual calibration keeps the previous result and prompts you to recalibrate.

> ![Automatic Calibration with 8 valid days out of 10, a 5,400 W baseline at 6,000 W estimated and 24 W typical error](docs/images/ecomain-solar-calibration-status.jpg)

On the **ecoSolarMonitor** device page, **Direct Calculation** adds only optimizable power. **Automatic Calibration** and **Manual Calibration** also show baseline power.

> ![All 14 device readings plus 5,400 W baseline power and 1,200 W optimizable power](docs/images/ecomain-solar-baseline-entities.jpg)

If estimated or actual power is missing, the calculated sensors show **Unavailable**. Automatic and manual calibration also require a valid result. If you see **Awaiting manual calibration**, run a calibration and accept the result.

### Transform Active Power or Remove an Extra Entity

Under **Next Action**, choose **Add Invert/Absolute Active Power Entity**. Enter a name, choose **Invert** or **Absolute Value**, select a source from the dropdown and save.

> ![ecoMain: Absolute Value with main_l1_power_rt selected in the source dropdown](docs/images/ecomain-transform-source.jpg)

To delete an extra entity, choose **Remove Extra Entity**, select the entity and submit **Continue**. **Back** or **Cancel** clears the pending selection. Select **Finish** in the menu to apply changes.

> ![Remove Extra Entity dropdown listing L1 power magnitude](docs/images/ecomain-remove-entity.jpg)

### Custom Formula Entities

Create a formula sensor from enabled measurements. It appears under **ecoMain**. Calculated baseline power, optimizable power and extra entities cannot be used as inputs. The built-in [optimizable power](#solar-power) feature needs no formula.

1. Enable the required measurement types in **Measurement Types**, then choose **Add Formula Entity**.
2. In **Formula Entity Settings**, enter a name and select **Result Type / Unit**. The options depend on the enabled measurements.
3. In **Select Source Entities**, choose at least one source. Sources are grouped by measurement type, and you can select across groups.
4. Enter the **Expression** using the displayed variables (`a`, `b`, etc.). Check the result unit, select **Save** and click **Submit**. Back in the menu, select **Finish** and click **Submit**.

Under **Active Power (W)**, ecoSolarMonitor offers estimated and actual power as formula inputs. **Active Energy (Cumulative, Wh)** lists cumulative, yesterday’s and today’s energy readings, such as `solar_today_actual_energy (Wh)`. Irradiance, module temperature, tilt angle and performance ratio have their own groups.

Each time you continue from the source page, check the variable mapping and re-enter the expression, even when editing. For a unitless result, choose **Number (No Unit)**.

> ![ecoMain: Extra Entities with Add Formula Entity selected](docs/images/ecomain-formula-add.jpg)

---

> ![Formula Entity Settings with Solar power difference and Active Power (W)](docs/images/ecomain-formula-setup.jpg)

---

> ![ecoMain: Select Source Entities with estimated and actual ecoSolarMonitor power in W](docs/images/ecomain-solar-formula-sources.jpg)

---

> ![ecoMain: Custom formula max(a-b,0) with estimated power as a and actual power as b](docs/images/ecomain-formula-expression.jpg)

| Formula | Result for two active power readings |
| --- | --- |
| `max(a-b,0)` | a minus b, with negative results set to 0 |
| `(a+b)/2` | Average active power of a and b |

- Supports `+`, `-`, `*`, `/`, parentheses, `abs`, `min`, `max` and `round`.
- Use **Edit Formula Entity** to change the name, sources or expression. Create a new entity to change result type or unit.
- To stop using a measurement, change the formula’s sources or delete the formula with **Remove Extra Entity**.
- Missing data or a calculation error makes the result unavailable.

### Installation Settings (Local Firmware 139 or Later)

Click **Configure** for the local ecoMain entry. The installation options are listed under **Next Action** on **Setup Device**.

#### Channel Configuration

1. Select **Channel Configuration** and click **Submit**. Under **Device**, choose ecoMain or a selected, online ecoSub. Leave **Continue** selected and click **Submit**.
2. Expand **Channel 1** through **Channel 10** and assign **Phase** (**L1, L2 or L3**) for each channel. Firmware 140 or later also shows **Current Transformer** (**30 A** or **100 A**).
3. Select **Save**, then **Finish** when back in the menu.

> ![Meter selection for Channel Configuration](docs/images/ecomain-channel-device.jpg)

---

> ![ecoMain Channel 1 set to phase L1 with a 100 A current transformer](docs/images/ecomain-channel-configuration.jpg)

#### ecoSolarMonitor Configuration

On firmware **140 or later**, with **ecoSolarMonitor** selected, choose **ecoSolarMonitor Configuration** and click **Submit**.

1. Enter **Total Max Power at STC** in **W**, as a whole number.
2. Enter the **Temperature Coefficient of Pmax** from the module datasheet in **%/°C**, with up to three decimal places.
3. In the **ecoMain** list and each displayed **ecoSub** list, select only the channels that measure inverter output (**Channel 1** to **Channel 10**).
4. Leaving a list empty clears that meter’s inverter channel selection. Meters that are not listed keep their settings.
5. Select **Save**, then **Finish** when back in the menu.

> ![ecoSolarMonitor set to 10,000 W and −0.35 %/°C with ecoMain channels 1–3 selected](docs/images/ecomain-solar-configuration.jpg)

> **Saving channel or PV settings updates the device immediately. Back and Cancel cannot undo saved changes.**

## Integration Entry Titles

Home Assistant uses these default titles for enecess entries.

- **Local:** `ecoMain <serial> (Local)`
- **Cloud:** `ecoMain <serial> (Cloud)`
- **ecoPlug** — `ecoPlug (<username>)`

For example: `ecoMain 12345678 (Local)` or `ecoMain 12345678 (Cloud)`.

---

## Entity Names and Meanings

For automations, copy the full entity ID from the entity page in Home Assistant. A sensor ID starts with `sensor.` and an ecoPlug switch ID starts with `switch.`. Extra entities use the names you enter during setup. You can rename them later.

### Measurement Locations and Entity Names

ecoMain / ecoSub names combine a location prefix with a measurement suffix:

| Location | Name prefix | Scope |
| --- | --- | --- |
| ecoMain phases | `main_l1`, `main_l2`, `main_l3` | Local only |
| ecoMain three-phase total | `main_all` | Some local readings and cloud |
| ecoMain channels | `main_ch1` … `main_ch10` | Local and cloud |
| Selected ecoSub channels | `sub1_ch1` … `sub3_ch10` | Ten per ecoSub; selected devices only |

ecoSub has no separate L1/L2/L3, three-phase total or frequency entities. “Channels” below includes ecoMain's ten channels and the ten channels of each selected ecoSub.

### Complete Local Measurement Catalog (Modbus)

Firmware **136–138** supports active power and forward and reverse active energy. These are the three defaults. Firmware **139 or later** supports all twelve types. Enable additional sensors in **Measurement Types**.

| Measurement type | HA name suffix / full name | Unit | ecoMain phases | ecoMain total | Channels | Selected by default |
| --- | --- | --- | --- | --- | --- | --- |
| Active Power | `power_rt` | W | ✓ | ✓ | ✓ | Yes |
| Forward Active Energy | `energy_fwd_total` | Wh | ✓ | ✓ | ✓ | Yes |
| Reverse Active Energy | `energy_rev_total` | Wh | ✓ | ✓ | ✓ | Yes |
| Forward Reactive Energy | `reactive_energy_fwd_total` | varh | ✓ | ✓ | ✓ | No |
| Reverse Reactive Energy | `reactive_energy_rev_total` | varh | ✓ | ✓ | ✓ | No |
| Apparent Energy | `apparent_energy_total` | VAh | ✓ | ✓ | ✓ | No |
| Apparent Power | `apparent_power_rt` | VA | ✓ | ✓ | ✓ | No |
| Reactive Power | `reactive_power_rt` | var | ✓ | ✓ | ✓ | No |
| Voltage | `voltage_rt` | V | ✓ | — | ✓ | No |
| Current | `current_rt` | A | ✓ | — | ✓ | No |
| Power Factor | `power_factor_rt` | None | ✓ | — | ✓ | No |
| Frequency | `main_frequency_rt` (full name) | Hz | — | — | — | No; one sensor on ecoMain |

Units are native units; HA may convert them for display according to your settings.

Examples: `main_l1_power_rt` is ecoMain L1 active power; `main_all_reactive_power_rt` is its three-phase reactive power total; `main_ch1_voltage_rt` is its channel 1 voltage; `sub1_ch1_reactive_energy_fwd_total` is ecoSub 1 channel 1 cumulative forward reactive energy.

#### Current Transformer (CT) Direction

The CT arrow marks the forward direction. `energy_fwd_total` records forward active energy and `energy_rev_total` reverse active energy; reactive energy also distinguishes directions. `_rt` means instantaneous and `_total` cumulative.

<a id="solar-entities"></a>

### ecoSolarMonitor

ecoSolarMonitor belongs to the current ecoMain and provides fourteen measurement types. The first five are selected by default; enable yesterday/today and other measurement types as needed.

| Measurement type | HA entity name | Unit | Selected by default |
| --- | --- | --- | --- |
| Irradiance | `solar_irradiance` | W/m² | Yes |
| Tilt Angle | `solar_tilt_angle` | ° | Yes |
| Module Temperature | `solar_module_temperature` | °C | Yes |
| Actual Power | `solar_actual_power` | W | Yes |
| Estimated Power | `solar_estimated_power` | W | Yes |
| Performance Ratio | `solar_performance_ratio` | % | No |
| Cumulative Actual Energy | `solar_actual_energy` | Wh | No |
| Cumulative Estimated Energy | `solar_estimated_energy` | Wh | No |
| Yesterday Performance Ratio | `solar_yesterday_performance_ratio` | % | No |
| Yesterday Estimated Energy | `solar_yesterday_estimated_energy` | Wh | No |
| Yesterday Actual Energy | `solar_yesterday_actual_energy` | Wh | No |
| Today Performance Ratio | `solar_today_performance_ratio` | % | No |
| Today Estimated Energy | `solar_today_estimated_energy` | Wh | No |
| Today Actual Energy | `solar_today_actual_energy` | Wh | No |

Today's energy starts accumulating again each day. Yesterday's energy and performance ratio show the previous day's data.

> ![ecoSolarMonitor: All fourteen enabled readings with names and units](docs/images/ecomain-solar-entities-all.jpg)

All three [calculation methods](#solar-power) add `solar_optimizable_power` (W) alongside the 14 device readings. **Automatic Calibration** and **Manual Calibration** share the same `solar_baseline_power` sensor (W).

### Complete Cloud Measurement Catalog

**Active Power** and **Active Energy (Accumulated And 1-Minute Increment)** are both selected by default. They apply to the ecoMain total and selected devices' channels, without per-phase readings.

| Measurement type | Meaning | HA name suffix | Unit |
| --- | --- | --- | --- |
| Active Power | 1-minute average active power | `power_avg_1m` | W |
| Active Energy (Accumulated And 1-Minute Increment) | 1-minute active energy increment | `energy_total_1m` | Wh |
| Active Energy (Accumulated And 1-Minute Increment) | Estimated cumulative active energy | `energy_accumulated` | Wh |

For example, ecoMain totals are `main_all_power_avg_1m`, `main_all_energy_total_1m` and `main_all_energy_accumulated`. For channels, replace the prefix with `main_ch1` or `sub1_ch1`.

For the Energy dashboard, choose the cumulative `energy_accumulated` entity rather than the `energy_total_1m` minute increment. The cloud cumulative value is an estimate; disconnections or restarts may cause inaccuracies.

### ecoPlug Entities

Each ecoPlug has three fixed cloud entities:

| Meaning | HA entity name | Unit |
| --- | --- | --- |
| Plug switch | Uses the plug's device name | — |
| Active Power | `power_rt` | W |
| Cumulative Active Energy | `energy_total` | kWh |

ecoPlug energy uses kWh; ecoMain uses Wh.

### ecoMain Extra Entities

Configure extra entities manually for local or cloud ecoMain:

| Operation | Sources and result |
| --- | --- |
| Invert | One active power source; result `-a` |
| Absolute Value | One active power source; result `abs(a)` |
| Sum | Sum of multiple active power or cumulative active energy sources of the same type |
| Average | Average of multiple active power or cumulative active energy sources of the same type |
| Custom formula | Enabled, supported measurements; types can be combined, but check units yourself |

Formula result types include power, energy, voltage, current, power factor, frequency and unitless numbers. Match the type and unit to the calculation. See “Custom Formula Entities” above for setup and expression rules.

---

## FAQ / Troubleshooting

### Q1: ecoMain does not appear under “Discovered”

Check that ecoMain and Home Assistant share a subnet / VLAN and that your router or firewall allows multicast / mDNS between the relevant interfaces. If discovery still fails, use **Manual Setup (Local)** with the IP address and serial number.

### Q2: “No compatible devices found”

- **Local:** check power and LAN access; try **Manual Setup (Local)** if discovery fails.
- For cloud setup, check that the ecoMain or ecoPlug you want to add is linked to the enecess app account you used to sign in.

### Q3: “Unable to connect to device”

Check the IP / hostname, network and firewall. Home Assistant must reach **TCP port 502**. Retry later if the device is restarting; firmware below **136** needs an update with the official tools.

### Q4: What firmware is required for local setup?

At least **136**. See the firmware overview at the start for additional measurements and installation features. Update through official enecess tools or the app; contact your installer or official support if you need help.

### Q5: “Unable to connect to the cloud service”

Check Home Assistant's internet connection and DNS. If enecess cloud is temporarily unavailable, try again later.

### Q6: “Invalid username or password”

Use the same credentials as the enecess app. Try logging into the app first. If needed, recover the account or reset its password there, then enter it in the integration.

### Q7: “This device has already been configured”

Each ecoMain can have one local entry and one cloud entry. Automatic discovery and manual setup both create a local entry. For ecoPlug, use **Configure** on the existing account entry to add more plugs.

### Q8: What can I change after setup?

For ecoMain, you can change the selected ecoSub devices, measurements and extra entities. With a local connection and compatible firmware, you can also configure channels and ecoSolarMonitor. For ecoPlug, you can add or remove plugs on the same account.

### Q9: An existing entry stops working after an integration update

Check the release notes for upgrade instructions. If Home Assistant asks you to sign in again, use the same enecess account as the existing entry.

### Q10: Why do I only see some sub-devices or channels?

Check power and wiring. Under **Configure**, select devices, enable the required **Measurement Types** and select **Finish**.

Local discovery lists online devices. A previously selected device stays selected when offline, but its sensors become unavailable. Before deselecting a device or measurement, remove any extra entities that depend on it.

### Q11: Why are some values always zero or negative?

- **CT direction:** check the arrow against the intended current direction. A reversed CT can cause negative power or increasing reverse energy.
- **No load:** without consumption, power and energy changes stay close to zero.
- In the cloud, ecoMain reports one-minute power averages. A brief change may be less visible in the average.

`*_energy_fwd_total` means cumulative forward energy; `*_energy_rev_total` means cumulative reverse energy.

### Q12: Why are there no L1/L2/L3 entities in cloud mode?

Per-phase measurements are local only. Cloud mode provides the ecoMain total and channels with minute-average power, minute energy increments and estimated cumulative energy. Names are listed in the cloud catalog above.

### Q13: How often does data update?

Local ecoMain polls every **5 seconds** by default. Under **Modbus Polling Interval**, choose **1, 5, 10, 30 or 60 seconds**. Cloud updates for ecoMain and ecoPlug arrive about every **60 seconds**. Cloud ecoMain reports one-minute power averages and energy increments. ecoPlug reports current power and cumulative energy.

### Q14: How are cloud credentials stored?

Cloud login details are saved in Home Assistant's configuration for future connections. Protect Home Assistant and its backups; remove the entry when you no longer need cloud access.

---

## Support / Feedback

When reporting a problem, include Home Assistant logs, the setup method (local discovery / local manual / cloud), your ecoMain / ecoSub model, installation and network details, and the exact error shown in the UI.
