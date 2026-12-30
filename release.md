# enecess Home Assistant Integration Release Notes

## v1.3.0

Release date: 2026-12-30

v1.3.0 adds an **Optimizable Power** sensor for ecoSolarMonitor. It measures the shortfall in solar output in watts, with a minimum of 0 W.

### Highlights

- **Direct Calculation** subtracts actual power from estimated power. It requires no calibration or history.
- **Automatic Calibration** and **Manual Calibration** subtract actual power from baseline power. The new **Baseline Power** sensor shows the current estimate adjusted using historical production data.
- **Automatic Calibration** attempts to update the result when the integration loads and daily at **00:10** local time.
- **Manual Calibration** lets you keep an existing result or compare baseline power and typical error before accepting a new one. Manual results never update automatically or expire.

### Changes

- Local discovery now offers **Retry** if no ecoMain is found. When adding ecoPlug, the form prompts you to select at least one plug if none is checked.
- The local Modbus polling interval, cloud ecoMain master and source for an active power transform now use dropdown lists.
- **Measurement Types** shows the firmware upgrade prompt only for local ecoMain devices running firmware below 139.
- In **Remove Extra Entity**, **Back** and **Cancel** clear the pending selection.
- Updated interface text and setup guides in all six languages, refreshed screenshots and added an example comparing solar power readings.

### Upgrade Notes

- Restart Home Assistant after upgrading. Optimizable power is off by default and requires a local ecoMain running firmware 140 or later.
- Before enabling it, select **Estimated Power** and **Actual Power** for ecoSolarMonitor under **Measurement Types**.

---

## v1.2.1

Release date: 2026-12-21

v1.2.1 raises the minimum Home Assistant version from **2025.9.0** to **2025.12.5**.

### Changes

- Removed code for older Home Assistant versions from local ecoMain discovery. The setup steps are unchanged.
- Local ecoMain connections now require `pymodbus` **3.11.2 or later**. Home Assistant selects a compatible version automatically.
- Updated tests for device discovery and device information. Compatibility tests passed on five Home Assistant versions, including **2026.12.2**.
- Updated the version requirement in the installation guides for all six languages.

### Upgrade Notes

- If your Home Assistant version is older than 2025.12.5, update it first. Restart Home Assistant after upgrading the integration.

---

## v1.2.0

Release date: 2026-12-08

v1.2.0 adds ecoSolarMonitor support and expands local ecoMain configuration.

### Highlights

- Added ecoSolarMonitor readings for irradiance, tilt, module temperature, and actual and estimated solar production, with energy and performance ratios for today and yesterday.
- Set channel phases in **Channel Configuration** on firmware 139 or later. Firmware 140 or later also supports branch CT selection and solar settings.
- Added solar readings as inputs for custom formulas.
- Choose the local ecoMain refresh interval during setup or later in **Configure**, even when only the main meter is online. The default is 5 seconds.

### Changes

- Improved local ecoMain refresh efficiency and adjusted sensor display precision.
- Improved cloud sign-in and compatibility with newer Home Assistant versions, and fixed issues when reloading or stopping the integration.
- If a cloud ecoMain meter stops responding, other meters keep updating. Saved ecoPlugs stay selected when discovery misses them. If discovery fails, use **Retry** in **Configure**.
- Updated setup guides, screenshots, and translations in all six supported languages.

### Upgrade Notes

- Upgrade through HACS or, on Home Assistant 2026.11 or later, through Marketplace. Restart Home Assistant after upgrading.
- Reload the integration after updating local ecoMain firmware so Home Assistant can detect the new capabilities.

---

## v1.1.1

Release date: 2026-10-18

v1.1.1 updates the enecess integration icons in Home Assistant.

### Changes

- Added enecess icons and logos for standard and high-resolution displays.

### Upgrade Notes

- Upgrade through HACS, then restart Home Assistant.

---

## v1.1.0

Release date: 2026-10-08

v1.1.0 expands ecoMain measurements and custom calculations, adds local channel phase settings, and improves configuration and connection recovery.

### Highlights

- Added measurement selection during ecoMain setup and in **Configure** options, so users can choose the sensors they need.
- Added nine optional local measurement types on firmware 139 or later: forward/reverse reactive energy, apparent energy, reactive power, apparent power, voltage, current, power factor, and frequency.
- Added local channel phase settings for ecoMain and selected online ecoSub devices.
- Added custom formula entities for calculations such as the difference between two power readings or net energy. Formulas can be added during setup and edited or removed later in **Configure**.
- Added **Back** and **Cancel** actions to configuration pages and improved setup guidance.
- Added Italian interface translations and documentation, and standardized product names to enecess, ecoMain, ecoSub, and ecoPlug.

### Changes

- Improved local discovery titles and device selection; **Automatic Discovery** now uses a **Select ecoMain** dropdown showing serial numbers and IP addresses.
- Measurement and formula source choices now reflect the device firmware, connection mode, and enabled measurements.
- Improved preservation of ecoMain settings and entity names when devices are temporarily unreachable or measurements become unavailable.
- Improved local and cloud connection recovery, cloud sign-in handling, and cleanup when reloading or stopping the integration.
- Improved cloud cumulative energy storage and recovery; calculations continue to work when the corresponding cumulative sensor is disabled.
- Improved ecoSub online status handling so an offline slave does not prevent other devices from updating.
- Improved ecoPlug switch feedback so an earlier poll does not overwrite a successful command, and improved handling of invalid readings.
- Improved handling of invalid cloud channel data so other valid readings continue updating.
- Updated sensor display units, precision, and translations, and refreshed setup documentation and screenshots across all six languages.

### Compatibility

- Requires Home Assistant **2025.9.0 or later**.
- Local ecoMain requires firmware **136 or later**. Firmware 136–138 supports active power and forward/reverse active energy; the additional measurements and channel phase settings require firmware **139 or later**.
- ecoMain cloud mode continues to offer power and energy. ecoPlug remains cloud-only.

### Upgrade Notes

- Upgrade through HACS, then restart Home Assistant. Keep a current Home Assistant backup before upgrading.
- Local ecoMain keeps active power and forward/reverse active energy enabled by default. Enable additional measurements in **Configure** as needed.
- After updating ecoMain firmware, reload the integration to refresh the available measurements and settings.
- Remove extra entities that use a measurement before deselecting it. When creating formulas, check that the calculation matches the chosen result unit.
- Cloud cumulative energy remains an estimate and may differ from local meter totals during network interruptions or restarts.

---

## v1.0.0

Release date: 2026-08-11

v1.0.0 is the first stable release of the enecess Home Assistant integration. It preserves the ecoMain and ecoPlug functionality from v0.1.3 and prepares the repository for inclusion in the HACS default integration list.

### Highlights

- Promoted the integration from test status to its first stable release.
- Added HACS repository validation and Home Assistant Hassfest workflows.
- Added the MIT License for the repository.
- Updated the English, German, French, Polish, and Simplified Chinese documentation for standard HACS installation.
- Continued using the existing enecess assets in the Home Assistant Brands repository.

### Compatibility

- ecoMain remains available through local Modbus TCP and the enecess cloud.
- ecoPlug remains available through the enecess cloud.
- Existing v0.1.3 ecoMain and ecoPlug entries do not require configuration migration.

### Upgrade Notes

- Upgrade through HACS, then restart Home Assistant.
- Review the release notes before upgrading and keep a current Home Assistant backup.

---

## v0.1.3

Release date: 2026-07-29

v0.1.3 adds cloud-only ecoPlug support, including multi-device account setup, plug control, real-time power and total-energy monitoring, and configurable plug selection after setup.

### Highlights

- Added **ecoPlug** as a supported device type through the enecess cloud.
- One cloud account entry can select and manage one or more ecoPlug devices by name and serial number.
- Each selected ecoPlug creates:
  - A cloud-controlled on/off switch.
  - A real-time power sensor in watts.
  - A total energy sensor in kilowatt-hours.
- Added an **Options / Configure flow** for changing the plugs selected under an existing ecoPlug account entry.
- Updated the English, German, French, Polish, and Simplified Chinese setup text and documentation for ecoPlug.

### Changes

- Added ecoPlug cloud API support for reading measurement data, reading switch state, and sending on/off commands.
- Added a dedicated ecoPlug cloud coordinator with approximately 60-second polling.
- ecoPlug data and state requests run independently per plug, so an ordinary request failure affects only the corresponding reading or state instead of discarding all available account data.
- Expired cloud authentication is refreshed and the failed operation is retried once; refreshed tokens are saved back to the config entry.
- Successful switch commands publish the accepted target state immediately, while later cloud polling remains authoritative.
- ecoPlug setup validates cloud credentials, lists compatible hardware, requires at least one selected plug, and prevents duplicate entries for the same cloud account.
- ecoPlug options refresh the account's current plug list and reload the entry after its selection changes.
- Added shared registry cleanup so entities and devices belonging to deselected ecoPlug devices are removed safely; existing ecoMain cleanup now uses the same helper.
- The integration now forwards both the sensor and switch platforms while preserving the existing ecoMain sensor behavior.

### Upgrade Notes

- Upgrade through HACS, then restart Home Assistant.
- Existing ecoMain entries continue to use their current local or cloud setup and entities.
- To add ecoPlug, select **ecoPlug** when adding the enecess integration, sign in with the enecess App account, and select one or more plugs.
- To change the selected plugs later, open **Settings -> Devices & services -> enecess -> Configure**.

### Known Limitations

- ecoPlug is supported through the enecess cloud only; local ecoPlug setup is not available.
- ecoPlug entries do not support Extra Entities.
- ecoPlug values and state depend on cloud availability and are normally refreshed approximately every 60 seconds.

---

## v0.1.2

Release date: 2026-07-27

v0.1.2 improves local ecoMain setup cleanup and limits the wait when a device does not provide a compatible firmware version register.

### Changes

- Local setup now always closes its temporary Modbus client when firmware validation finishes or exits early.
- Firmware-register validation is now limited to 5 seconds. v0.1.1 already returned **Device firmware version is too old** after pymodbus finished retrying; v0.1.2 bounds that wait.
- pymodbus may still log the initial unsupported or malformed Modbus response before the integration displays the firmware error.
- Firmware validation stops before reading ecoSub online-status registers when the firmware is too old or the firmware register cannot be read.
- The firmware register address remains 3009, the minimum supported firmware remains 136, and normal coordinator polling is unchanged.

---

## v0.1.1

Release date: 2026-06-17

v0.1.1 focuses on improving ecoMain usability after the first setup, adding configurable derived sensor entities, and making cloud energy data easier to use in Home Assistant.

### Highlights

- Added **Extra Entities** for ecoMain.
  - Create inverted power entities from existing power sensors.
  - Create absolute-value power entities from existing power sensors.
  - Create sum entities from multiple power or energy sensors of the same type.
  - Create average entities from multiple power or energy sensors of the same type.
- Added an **Options / Configure flow** for existing ecoMain entries.
  - Adjust selected ecoSub slave devices after setup.
  - Add or remove Extra Entities after setup.
  - Apply option changes by automatically reloading the integration entry.
- Added cloud-side accumulated energy sensors.
  - Raw cloud `*_energy_total_1m` entities are now documented as 1-minute energy increments.
  - New `*_energy_accumulated` entities provide Home Assistant-side accumulated energy meters for use in the Energy Dashboard.
- Improved Home Assistant sensor metadata.
  - Power sensors now expose the correct power device class and measurement state class.
  - Cumulative energy sensors now expose the correct energy device class and total-increasing state class.
  - Numeric sensors now use a default suggested display precision.
- Updated setup/options text and added Polish documentation and Home Assistant UI translation.
- Updated README documentation and screenshots for the new Extra Entities and Options flows.

### Changes

- New helper module for shared ecoMain option/entity logic:
  - Builds entity descriptions from entry data and mutable options.
  - Generates stable unique IDs for normal and extra sensors.
  - Normalizes Extra Entity configuration.
  - Tracks expected device and entity registry identifiers.
- Existing entries now clean up registry entries for ecoSub devices and sensors that are no longer selected.
- Local and cloud coordinators now build ecoMain specs from entry options, so changed ecoSub selections are reflected after reload.
- Cloud hardware channel parsing is more defensive when channel numbers are missing or non-numeric.
- Duplicate local discovery handling now updates stored mDNS/IP data for already configured local-auto entries instead of starting a duplicate entry flow.
- Cloud master selection values are normalized as strings for selector compatibility.

### Upgrade Notes

- Upgrade from v0.1.0 through HACS, then restart Home Assistant.
- Existing entries should continue to work, but this is still a test-version integration. If an entry behaves unexpectedly after upgrade, remove the entry and add it again.
- To edit an existing entry, open **Settings -> Devices & services -> enecess -> Configure**.
- Mutable settings:
  - selected ecoSub slaves
  - Extra Entity configuration
- Immutable settings:
  - device type
  - add method
  - selected ecoMain master / serial number
- For cloud mode, prefer `*_energy_accumulated` entities in the Home Assistant Energy Dashboard. The raw `*_energy_total_1m` entities are per-minute increments, not lifetime counters.
- Cloud accumulated energy is best-effort because the cloud API currently does not provide a timestamp or sample ID for each energy increment.

### Known Limitations

- The integration is still a test version, and migration behavior is not yet fully finalized.
- Changing device type, add method, or the selected ecoMain master still requires deleting and re-adding the integration entry.
- Cloud accumulated energy may be less precise than local Modbus lifetime counters, especially around restarts or repeated cloud samples.

---

## v0.1.0

Release date: 2025-12-30

v0.1.0 is the first test release of the enecess Home Assistant custom integration. It provides initial ecoMain support through both local Modbus TCP and the enecess cloud.

### Highlights

- Added ecoMain support as a Home Assistant custom integration.
- Added local ecoMain connection support through Modbus TCP.
- Added zeroconf / mDNS discovery for local ecoMain devices.
- Added manual local setup by ecoMain serial number and IP/hostname.
- Added cloud setup through enecess App account login.
- Added ecoSub slave selection during setup.
- Added ecoMain and ecoSub sensor entities for power and energy data.
- Added HACS custom repository installation documentation.
- Added multilingual README documentation:
  - English
  - German
  - French
  - Simplified Chinese

### Supported Setup Methods

- **Automatic Discovery (Local)**
  - Uses zeroconf / mDNS to find ecoMain devices on the same LAN.
  - Lets the user select a discovered ecoMain, confirm device information, and choose online ecoSub slaves.
- **Manual Setup (Local)**
  - Lets the user enter ecoMain serial number and IP/hostname manually.
  - Connects through Modbus TCP and detects online ecoSub slaves.
- **Account Login (Cloud)**
  - Uses the same account and password as the official enecess App.
  - Lists available ecoMain masters from the cloud account.
  - Lets the user select available ecoSub slaves.

### Entity Coverage

- Local mode:
  - ecoMain L1/L2/L3 real-time power.
  - ecoMain total real-time power.
  - ecoMain forward/reverse accumulated energy.
  - ecoMain branch channel real-time power and forward/reverse accumulated energy.
  - ecoSub branch channel real-time power and forward/reverse accumulated energy.
- Cloud mode:
  - ecoMain total 1-minute average power and 1-minute energy increments.
  - ecoMain branch channel 1-minute average power and 1-minute energy increments.
  - ecoSub branch channel 1-minute average power and 1-minute energy increments.

### Known Limitations

- v0.1.0 is a test release.
- Existing entries cannot be edited in place in v0.1.0.
- Changing host, add method, selected slaves, or selected ecoMain requires deleting and re-adding the integration entry.
- Upgrade and migration behavior is not finalized.
- Minimum supported ecoMain firmware version may change in future releases.
