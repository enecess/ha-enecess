"""Define local register layouts and cloud readings for ecoMain and ecoSub."""

from ..const import CONF_ECOMAIN_AVAILABLE_SLAVES
from ..model import RegisterSpec

DEFAULT_LOCAL_MEASUREMENTS = ("power", "energy_forward", "energy_reverse")
LOCAL_MEASUREMENTS = (
    "energy_forward",
    "energy_reverse",
    "reactive_energy_forward",
    "reactive_energy_reverse",
    "apparent_energy",
    "power",
    "reactive_power",
    "apparent_power",
    "voltage",
    "current",
    "power_factor",
    "frequency",
)
DEFAULT_CLOUD_MEASUREMENTS = ("power", "energy")
CLOUD_MEASUREMENTS = ("energy", "power")

# Measurement: key suffix, main base, branch base, width, scale, signed, kind.
_LOCAL_LAYOUT = {
    "power": ("power_rt", 1000, 1008, 2, 0.01, True, "power"),
    "energy_forward": ("energy_fwd_total", 0, 32, 4, 0.001, False, "energy"),
    "energy_reverse": ("energy_rev_total", 16, 192, 4, 0.001, False, "energy"),
    "reactive_energy_forward": (
        "reactive_energy_fwd_total",
        352,
        384,
        4,
        0.001,
        False,
        "reactive_energy",
    ),
    "reactive_energy_reverse": (
        "reactive_energy_rev_total",
        368,
        544,
        4,
        0.001,
        False,
        "reactive_energy",
    ),
    "apparent_energy": (
        "apparent_energy_total",
        704,
        720,
        4,
        0.001,
        False,
        "apparent_energy",
    ),
    "apparent_power": ("apparent_power_rt", 900, 908, 2, 0.01, True, "apparent_power"),
    "reactive_power": (
        "reactive_power_rt",
        1100,
        1108,
        2,
        0.01,
        True,
        "reactive_power",
    ),
    "voltage": ("voltage_rt", 1200, 1209, 1, 0.01, False, "voltage"),
    "current": ("current_rt", 1201, 1210, 1, 0.01, False, "current"),
    "power_factor": ("power_factor_rt", 1202, 1211, 1, 0.01, True, "power_factor"),
}


def normalize_slaves(slaves: list[int] | list[str] | None) -> list[int]:
    """Use each selected child once, defaulting to the three meter children."""
    return sorted(
        {int(s) for s in (CONF_ECOMAIN_AVAILABLE_SLAVES if slaves is None else slaves)}
    )


def build_meter_specs(
    slaves: list[int], measurement_types: list[str] | None
) -> list[RegisterSpec]:
    """Build local registers for the master and selected meter channels."""
    selected = set(
        DEFAULT_LOCAL_MEASUREMENTS if measurement_types is None else measurement_types
    )
    devices = [0, *(device for device in slaves if 1 <= device <= 3)]
    specs = []
    for measurement, (
        suffix,
        main,
        branch,
        width,
        scale,
        signed,
        kind,
    ) in _LOCAL_LAYOUT.items():
        if measurement not in selected:
            continue

        # Calls finish in this iteration; the helper never escapes the loop.
        def add(prefix, address, device):
            specs.append(
                RegisterSpec(
                    key=f"{prefix}_{suffix}",  # noqa: B023
                    kind=kind,  # noqa: B023
                    device_index=device,
                    address=address,
                    regs=width,  # noqa: B023
                    scale=scale,  # noqa: B023
                    measurement_type=measurement,  # noqa: B023
                    signed=signed,  # noqa: B023
                )
            )

        step = 3 if width == 1 else width
        phases = ("l1", "l2", "l3") if width == 1 else ("l1", "l2", "l3", "all")
        for index, phase in enumerate(phases):
            add(f"main_{phase}", main + index * step, 0)
        for device in devices:
            prefix = "main" if device == 0 else f"sub{device}"
            for channel in range(1, 11):
                add(
                    f"{prefix}_ch{channel}",
                    branch + (device * 10 + channel - 1) * step,
                    device,
                )
    if "frequency" in selected:
        specs.append(
            RegisterSpec(
                key="main_frequency_rt",
                kind="frequency",
                device_index=0,
                address=1400,
                regs=1,
                scale=0.01,
                measurement_type="frequency",
            )
        )
    return specs


def build_specs_cloud(slaves=None, measurement_types=None) -> list[RegisterSpec]:
    """Select cloud power or both delta and accumulated energy sensors."""
    selected = set(
        DEFAULT_CLOUD_MEASUREMENTS if measurement_types is None else measurement_types
    )
    specs = []
    targets = [("main_all", 0)]
    for device in [0, *normalize_slaves(slaves)]:
        prefix = "main" if device == 0 else f"sub{device}"
        targets.extend((f"{prefix}_ch{channel}", device) for channel in range(1, 11))
    for prefix, device in targets:
        if "power" in selected:
            specs.append(
                RegisterSpec(
                    key=f"{prefix}_power_avg_1m",
                    kind="power",
                    device_index=device,
                    measurement_type="power",
                )
            )
        if "energy" in selected:
            delta_key = f"{prefix}_energy_total_1m"
            specs.append(
                RegisterSpec(
                    key=delta_key,
                    kind="energy_delta",
                    device_index=device,
                    measurement_type="energy",
                )
            )
            specs.append(
                RegisterSpec(
                    key=f"{prefix}_energy_accumulated",
                    kind="energy_accumulated",
                    device_index=device,
                    source_key=delta_key,
                    measurement_type="energy",
                )
            )
    return specs
