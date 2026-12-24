# Home Assistant compatibility checks

The matrix tests Home Assistant **2025.12.5** and **2026.12.2** plus the
newest available stable patch for March, June, and September 2026. The minimum
is also declared in `hacs.json`. The upper endpoint is a test target only.
The runner uses PyPI release metadata and requires at least one distribution
that has not been yanked. If either exact endpoint is unavailable, the runner
exits before creating environments or installing packages.

## Run in WSL

Copy the repository to `/dev-tmp` before installing dependencies or running
tests. Install `uv` in an isolated tools environment and put it on PATH, or
pass its absolute executable path with `--uv`. Start from the checkout you
want to test and prepare a fresh source mirror for every run.

```sh
checkout="$(pwd -P)"
work="$(mktemp -d /dev-tmp/ha-enecess-compatibility.XXXXXXXX)"
mirror="$(mktemp -d "$work/source.XXXXXXXX")"
printf 'From %s\nInto %s/\n' "$checkout" "$mirror"
```

Verify the printed paths and the quoted arguments before copying the four
inputs. Continue in the same shell.

```sh
rsync -a --exclude=__pycache__ -- "$checkout/custom_components" "$checkout/tests" \
  "$checkout/hacs.json" "$checkout/ruff.toml" "$mirror/"
cd "$mirror"
python3 tests/compatibility/run_matrix.py --work-dir "$work"
```

The runner creates one virtual environment per HA release, runs dependency
validation, existing offline unit tests, real-HA smoke tests and compilation,
and retains separate logs, package versions and `results/summary.json`.
The exact selected releases and Python versions are written to
`results/matrix.json` before any environment is created or installed. Metadata
and constraint downloads have bounded response sizes and a 30-second timeout.
Any failed command produces a nonzero final exit status. `uv` can download
Python 3.13/3.14 when a suitable interpreter is unavailable.

The runner uses Python 3.13 for HA 2025.12.5 and Python 3.14 for the sampled
2026 releases, which require Python 3.14.2 or newer. The matrix installs
dependencies from the production manifest under each release's official
`homeassistant/package_constraints.txt`. The manifest requires `pymodbus>=3.11.2`.
Each HA release selects its compatible version. The freeze log records the
resolved dependencies for each environment.

The standalone offline suite pins `pymodbus==3.15.0` for reproducibility.
Keep `tests/requirements.txt` out of HA environments because it pins HA-owned
dependencies to different versions.

## Coverage and limits

Run the two suites in separate processes to prevent the existing offline
suite's HA doubles from affecting real-HA smoke checks:

```sh
python -m unittest discover -s tests -v
python -m unittest discover -s tests/compatibility -v
```

The runtime suite imports every production module and exercises real HA config
and options flow schemas, config entries, registries, coordinators and entity
classes. It covers ecoMain local/cloud setup and unload, and ecoPlug cloud
setup, readings and switch control. All product network calls use fictional
fixtures. Platform forwarding/unloading is mocked; platform setup functions
are invoked directly to collect entities. Focused regressions additionally use
real EntityPlatform registration to check existing entity IDs and user names,
and rollback after partially completed platform setup. Other regressions cover
failed/cancelled setup, HA stop, failed unload, cloud authentication and reauth,
error classification, transition-only logging and energy accumulation during
failed polling. Tests do not cover frontend flows, complete HA startup,
complete recorder startup or real devices/cloud services. Cloud energy checks
exercise HA storage reload and migration of native RestoreSensor data, including
disabled source entities, formula callback order and removal of entry-owned totals.

`test_runtime.py` verifies that the registered `config_flow.ConfigFlow` creates
`flows.options.EnecessOptionsFlow`, including the local menu for entries with
no saved add method. `test_discovery_flow.py` exercises the discovery card and
the browser in `flows/ecomain/local.py`. `test_registry_capabilities.py` checks
both load-time cleanup and the explicit deselections submitted through the
options flow to `registry.async_remove_deselected_entries`.

Network recovery regressions use fictional HTTP responses and a loopback Modbus
TCP peer with the real installed pymodbus client. They cover a lost reply,
retry exhaustion, background reconnect, client reuse, read/write cancellation,
per-endpoint cloud recovery, partial ecoPlug availability, and whole-poll
deadlines. No physical devices or cloud accounts are contacted. See the
[network recovery policy](network-recovery.zh-CN.md) for parameters
and the distinction between reads and writes.

Formula flow coverage checks that result selection precedes grouped source
selection and expression entry. Source groups use dropdown multiselect and are
independent of the result type, including unitless number results. At least one
source is required across the optional groups. Cumulative active energy,
cumulative reactive energy, cumulative apparent energy and cloud per-minute
active energy increments are
separate groups. Sources must be firmware-supported and already enabled;
unsupported or empty groups are hidden and measurements are not enabled
automatically. Every source-page submission regenerates variable bindings from
`a` and clears the previous expression, including during editing or after going
back. Cancelling the source page creates no formula. Capability coverage includes
firmware 136/138/139, unknown firmware, cloud mode and selected measurement
subsets, including detected firmware through measurement selection into the
formula wizard. Transform/aggregate actions retain their availability
constraints. Firmware read failures and unsupported versions share the local
connection error, which includes the minimum firmware requirement.

Event-controlled ecoPlug tests exercise polls overlapping successful, failed and
cancelled control commands, per-device isolation and authoritative later polls.
Numeric payload regressions reject booleans while preserving real zero values.
Control-health regressions keep relay acknowledgments independent from measurement
polling: repeated commands preserve the poll deadline, only an acknowledged relay
recovers after an account failure, later attempts expire old confirmations, and
live cancellation publishes availability without shutdown callbacks.

Discovery regressions use the real HA flow manager to check pending-flow
deduplication, ignored discoveries and cancellation that retains the original
discovery card and identity. Notification regressions check unchanged local and
ecoPlug data, availability recovery and immediate control updates. Cloud energy
continues counting identical successful deltas and excludes failed polls; pending
storage checkpoints are not postponed by additional refreshes. Missing storage
works for both energy-enabled and power-only entries. Legacy native Wh totals
are migrated even when their entity is disabled and renamed; existing entry
storage, including an empty store, takes precedence. Restored totals skip the
first sample and continue accumulating on later successful polls. Current HA's
registry-aware stored-state accessor and older HA's state lookup share this
coverage. Entity tests preserve unique IDs, entity IDs and user names while
checking the display-name composition appropriate to each HA release.

Protocol 1.0.5 regressions check apparent-energy metadata and UInt64 decoding,
ecoSub online-status filtering and recovery, cross-device formula availability,
and preservation of configured entity IDs, custom names and disabled choices
when firmware capabilities change or the device is temporarily unreachable.

Protocol 1.0.6 checks exercise firmware-140 ecoSolarMonitor measurements with
all fourteen optional readings, unchanged five defaults, real HA sensor metadata
and key-based names. Direct today energy counters retain `TOTAL_INCREASING`,
while yesterday energy and daily performance-ratio snapshots have no state class.
Daily reset-to-zero, changes in either direction and offline recovery publish
current scaled device values without integration-side accounting. Real EntityPlatform
registration checks solar-only parent/child linkage and preserves custom names. Native HA
section and numeric-selector schemas are serialized and submitted for channel/CT
and centralized PV commissioning, including incomplete Back/Cancel inputs,
unknown stored choices and visible error locations. Serialization uses HA's
flow API view so each release exercises its own serializer without installing
an obsolete serializer just for tests. Formula checks include the
four solar input groups plus daily energy and performance-ratio sources in the
existing groups, with explicit source keys and unchanged formula result types.
Real registries preserve daily entity IDs, custom names and disabled selections
through capability loss until explicit deselection. Modbus settings and readback
tests use simulated responses; this is schema/runtime coverage, not a browser or hardware test.

Solar calibration coverage uses synthetic five-minute statistics in
`test_solar_history.py` to check pairing, unit conversion requests, retention
and time boundaries against real HA registry identities. The offline suite
checks the estimator with simulated power curves. In the runtime suite,
`test_ecomain_solar.py` uses EntityPlatform to check sensor updates without
another poll. `test_solar_calibration_runtime.py` covers automatic storage,
expiry and removal, plus manual restoration after 30 days without Recorder.
`test_solar_calibration_flow.py` checks localized previews, a single history
read per run and a warning when baseline power falls despite a lower error.
`test_solar_settings_flow.py` exercises Save and Finish through the native
options manager. It covers reuse of a valid automatic result, the pending
manual state and automatic result invalidation when history limits change.
With simulated Modbus writes it also checks that a verified partial change
keeps the manual result and recalibration reminder across cancellation,
clearing the start time and reloading the entry.

ecoPlug lifecycle regressions cancel in-flight polls, authentication refreshes,
and queued controls during unload or shutdown, and reject new requests after
shutdown. Cloud channel parsing rejects invalid identifiers while retaining valid
readings and zero values.

The five-release matrix covers protocol 1.0.6. Its logs and
`results/summary.json` report the test counts and outcomes for each run. Passing
these checks does not imply that uncovered behavior or all HA quality-scale
requirements are correct.

## Code style

Run Ruff in the same WSL source copy:

```sh
uv tool run --from ruff==0.16.3 ruff check custom_components/enecess
uv tool run --from ruff==0.16.3 ruff format --check custom_components/enecess
```

`ruff.toml` follows HA Core 2026.9.4's rule selection and complexity limit.
It targets Python 3.13, permits package-relative imports in this standalone
integration, and omits Core's Python 3.14-only ban on future annotations.
Narrow inline exceptions document intentional UI error boundaries and an
immediately invoked loop helper; they do not disable those checks globally.

Automatic reauth regressions start both ecoMain and ecoPlug flows through real
HA config entries, load all six locale resources through HA's translation cache,
and resolve the displayed flow titles and form field labels. Discovery titles
are checked with and without loaded translations. Persisted JSON slave-map keys
are normalized before cloud polling while retaining their hardware request
targets and accumulated-energy keys. Shared sensor identity and cloud-energy
regressions continue to exercise the same base sensor used in production.
