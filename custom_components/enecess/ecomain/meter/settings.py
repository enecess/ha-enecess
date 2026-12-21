"""Read and verify ecoMain and ecoSub meter phase and CT settings."""

from dataclasses import dataclass

from ...clients.modbus import EnecessModbusClient
from ..access.local.registers import (
    IO_ERRORS,
    async_write_verified,
    validate_device_index,
)

_PHASES = ("L1", "L2", "L3")
_CHANNELS = tuple(f"channel_{channel}" for channel in range(1, 11))


@dataclass(frozen=True)
class ChannelSettings:
    """Expose device choices. Omitted or unselected write fields stay untouched."""

    phases: dict[str, str | None]
    transformers: dict[str, str | None]


async def async_read_phases(
    client: EnecessModbusClient, device_index: int
) -> dict[str, str | None]:
    """Read ten phases, leaving undefined low-bit values unselected."""
    settings = await async_read_channel_settings(
        client, device_index, include_transformers=False
    )
    return settings.phases


async def async_read_channel_settings(
    client: EnecessModbusClient, device_index: int, *, include_transformers: bool = True
) -> ChannelSettings:
    """Read phase selections and CTs when the firmware supports them."""
    validate_device_index(device_index)
    return await _async_read_channel_settings(
        client, device_index, include_transformers=include_transformers
    )


async def _async_read_channel_settings(
    client: EnecessModbusClient, device_index: int, *, include_transformers: bool
) -> ChannelSettings:
    result = await client.read_holding_registers(2000 + 10 * device_index, 10)
    phases = {}
    for channel, register in zip(_CHANNELS, result.registers, strict=True):
        value = register & 3
        phases[channel] = _PHASES[value] if value < 3 else None
    if not include_transformers:
        return ChannelSettings(phases=phases, transformers={})
    transformers = await client.read_holding_registers(2043 + 10 * device_index, 10)
    return ChannelSettings(
        phases=phases,
        transformers={
            channel: str(value) if value in (30, 100) else None
            for channel, value in zip(_CHANNELS, transformers.registers, strict=True)
        },
    )


async def async_write_phases(
    client: EnecessModbusClient,
    device_index: int,
    desired: dict[str, str],
    *,
    current: dict[str, str | None] | None = None,
) -> dict[str, str]:
    """Save changed phases and return per-channel write or verification errors."""
    validate_device_index(device_index)
    for channel, phase in desired.items():
        if channel not in _CHANNELS or phase not in _PHASES:
            raise ValueError(f"Invalid channel phase: {channel}={phase!r}")
    if not desired:
        return {}
    if current is None:
        try:
            settings = await _async_read_channel_settings(
                client, device_index, include_transformers=False
            )
            current = settings.phases
        except IO_ERRORS:
            return dict.fromkeys(desired, "phase_write_failed")
    return await _async_apply_phases(client, device_index, desired, current)


async def _async_apply_phases(
    client: EnecessModbusClient,
    device_index: int,
    desired: dict[str, str],
    current: dict[str, str | None],
) -> dict[str, str]:
    errors = {}
    for channel, phase in desired.items():
        if current[channel] == phase:
            continue
        address = 2000 + 10 * device_index + _CHANNELS.index(channel)
        value = _PHASES.index(phase)
        try:
            # Never propagate reserved bits into a write.
            await client.write_register(address, value)
        except IO_ERRORS:
            errors[channel] = "phase_write_failed"
            continue
        try:
            actual = (await client.read_holding_registers(address, 1)).registers[0]
            if actual & 3 != value:
                errors[channel] = "phase_verify_failed"
        except IO_ERRORS:
            errors[channel] = "phase_verify_failed"
    return errors


async def async_write_channel_settings(
    client: EnecessModbusClient,
    device_index: int,
    desired: ChannelSettings,
    *,
    include_transformers: bool = True,
) -> dict[str, str]:
    """Apply a validated patch, retaining successes for a subsequent retry."""
    validate_device_index(device_index)
    if not isinstance(desired, ChannelSettings):
        raise TypeError("desired must be ChannelSettings")
    desired_transformers = desired.transformers if include_transformers else {}
    for selections, choices in (
        (desired.phases, _PHASES),
        (desired_transformers, ("30", "100")),
    ):
        if not isinstance(selections, dict) or any(
            key not in _CHANNELS or (value is not None and value not in choices)
            for key, value in selections.items()
        ):
            raise ValueError("Invalid channel settings choices")
    phases = {key: value for key, value in desired.phases.items() if value is not None}
    transformers = {
        key: value for key, value in desired_transformers.items() if value is not None
    }
    fields = [
        *(f"{key}_phase" for key in phases),
        *(f"{key}_transformer" for key in transformers),
    ]
    if not fields:
        return {}
    try:
        current = await _async_read_channel_settings(
            client, device_index, include_transformers=include_transformers
        )
    except IO_ERRORS:
        return dict.fromkeys(fields, "write_failed")

    phase_errors = await _async_apply_phases(
        client, device_index, phases, current.phases
    )
    errors = {
        f"{key}_phase": error.removeprefix("phase_")
        for key, error in phase_errors.items()
    }
    writes = [
        (
            f"{key}_transformer",
            2043 + 10 * device_index + _CHANNELS.index(key),
            int(value),
        )
        for key, value in transformers.items()
        if value != current.transformers[key]
    ]
    for field, address, value in writes:
        error = await async_write_verified(client, address, [value])
        if error is not None:
            errors[field] = error
    return errors
