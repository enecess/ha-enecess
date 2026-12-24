# Offline unit tests

Run builds, compilation and tests in WSL after copying the repository with
`rsync` to a dedicated directory under `/dev-tmp`. Start in the checkout
you want to test in WSL, using Python 3.12 or later with `venv` and pip support.
Prepare a fresh mirror so deleted modules from earlier runs cannot be imported.

```sh
checkout="$(pwd -P)"
mirror="$(mktemp -d /dev-tmp/ha-enecess-tests.XXXXXXXX)"
printf 'From %s\nInto %s/\n' "$checkout" "$mirror"
```

Check both printed paths and the quoted arguments before running the copy
in the same shell.

```sh
rsync -a --exclude=__pycache__ -- "$checkout/custom_components" "$checkout/tests" \
  "$checkout/hacs.json" "$checkout/ruff.toml" "$mirror/"
cd "$mirror"
python3 -m venv /dev-tmp/ha-enecess-tests-venv
/dev-tmp/ha-enecess-tests-venv/bin/python -m pip install -r tests/requirements.txt
/dev-tmp/ha-enecess-tests-venv/bin/python -m unittest discover -s tests -v
```

The suite exercises production register decoding and configuration flows with in-memory Modbus responses and isolated Home Assistant framework doubles. All device identifiers in test fixtures are synthetic. Tests do not connect to devices, cloud accounts, or deployment servers.

Coverage includes the firmware 136 baseline, firmware 139 channel-phase configuration and extended measurements, measurement selection and defaults, register addresses and signed values, read-block boundaries, phase writes and readback verification, partial failures and retries, default product-name migration, formula validation and evaluation, formula flow and sensor behavior, and translation consistency.
Energy reads preserve complete values and force device-region boundaries at registers 352 and 704.

Protocol 1.0.5 coverage includes the corrected reactive-energy addresses and
optional apparent-energy selection and formulas. Options regressions preserve
configured measurements, formulas and entity identities during temporary
connection failures or capability loss.

Protocol 1.0.6 coverage adds confirmed firmware-140 gating, the fourteen optional
ecoSolarMonitor measurements and unchanged five defaults, signed/scaled register decoding,
master-owned child-index-4 identities, solar-only selection and grouped formula
inputs. Simulated hardware checks cover channel phase/CT settings, PV capacity
and temperature coefficient, inverter-channel masks, changed-value writes and
readback errors. Flow journeys cover per-meter channel sections, centralized
ecoSolarMonitor commissioning, immediate hardware saves, Back/Cancel drafts,
and preservation of hidden/offline selections. Measurement labels use Title Case;
physical solar sensor names retain their measurement keys. Direct daily readings
cover yesterday/today performance ratios and estimated/actual energy, exact
selected read blocks `(4000, 1)`, `(4002, 1)`, `(4004, 32)`, partial complete-value
reads, UInt64 high bits and signed ratios. The fixtures exercise today's counters
resetting to zero, yesterday's values changing in both directions and offline
recovery without derived totals. Today's native energy counters use
`TOTAL_INCREASING`; yesterday's energies and both daily ratios have no state class.
The corrected protocol uses Int32 power at 4006/4008 (0.01 W), UInt64 energy at
4010/4014 and 4019/4023/4028/4032 (0.001 Wh), Int16 daily ratios at 4018/4027
(0.1 %). Register 4001 measures uncompensated irradiance and 4003 the irradiance
sensor's internal temperature; neither measurement is exposed and neither register
is polled by this integration. PV capacity remains UInt32, 0–4294967295 W.

These tests do not replace validation in a complete Home Assistant runtime or frontend.

Solar calibration tests use synthetic five-minute samples to check the fitted
baseline and power gap during shading, clipping, normal production and zero output.
Comparison tests evaluate both baselines at the same estimates and both typical
errors on the same samples. Options tests use HA doubles for history limits,
local times, preview navigation and retaining a selection after a failed run.
In-memory Modbus tests check that only verified installation changes set a
new start, including partial saves.
The [compatibility suite](compatibility/README.md) supplies synthetic Recorder
rows and exercises installed HA selectors, EntityPlatform and Store.

Setup and options share the local validation path. Regression coverage includes
bounded firmware reads, detected firmware on later read failures, online slave
selection and connection cleanup on cancellation. Cloud accumulation and restore
checks run in the real-HA compatibility suite instead of using sensor doubles.

For isolated checks against installed Home Assistant releases, see
[the compatibility matrix](compatibility/README.md). It tests the exact endpoints
2025.12.5 and 2026.12.2 and the newest available stable patch in each intervening
quarterly sample month. Its smoke suite uses real HA objects and runs separately
from the framework doubles above.

`flow_test_support.py` loads `ConfigFlow` from `config_flow.py` after installing
the offline HA doubles. Use `ConfigFlow.async_get_options_flow(entry)` for
existing entries. The setup and options journeys in `test_flow_setup_journeys.py`
and `test_flow_options_journeys.py` patch discovery and refresh where the
clients are used in `flows/ecomain/local.py`, `flows/ecomain/cloud.py` and
`flows/ecoplug.py`. The options host in `flows/options.py` calls `registry.py`
on Finish. `test_options_offline_preservation.py` checks that cleanup retains
offline measurements until the user explicitly deselects them.

Flow journey tests start at setup or options entry points and submit the schema
returned by each page. The selector double rejects unavailable choices and wrong
value types. Use only displayed choices and actions in journeys. Keep duplicate
or unavailable selections out of those tests and avoid assertions that merely
test the selector double. In `test_flow_input_validation.py`, the cloud confirmation
test calls the handler directly with duplicate and unsupported child IDs to
check the saved selection and serial map. Keep validation tests for user-entered
text, empty selections, persisted configuration and device/API responses at
their respective boundaries.

Journey tests cover cancellation at every setup page, Back, successful
creation, cloud errors and retries, changed devices and credentials, formula
source changes, dependent entities, and preservation of offline selected devices.
Cancellation assertions check both the destination and the absence of entry
creation, registry changes, or additional network and device commands.
For discovery-card flows, cancellation must return a form in the same flow,
restore the original discovered device, and clear all settings and drafts.
Tests also verify that the initial form has no action selector and that setup
can complete with new selections after a reset.

## Local hardware tests

Keep any real-device scripts, credentials, device captures, and test results in `.superpowers/device-tests/`. That directory is ignored by Git and sits outside unit-test discovery. No real-device test scripts are included in this repository's committed test suite. Run local hardware tests only when explicitly requested.
