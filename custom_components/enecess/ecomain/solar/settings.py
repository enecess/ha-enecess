"""Read and verify ecoMain solar parameters and inverter assignments."""

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from decimal import Decimal

from ...clients.modbus import EnecessModbusClient, decode_int16, decode_int32_word_swap
from ..access.local.registers import (
    IO_ERRORS,
    async_write_verified,
    validate_device_index,
)
from ..const import CONF_ECOMAIN_SOLAR_CAPACITY_MAX

_INVERTER_CHANNELS = tuple(str(channel) for channel in range(1, 11))


@dataclass(frozen=True)
class SolarSettings:
    """Expose host parameters and only the requested inverter groups."""

    capacity: int
    temperature_coefficient: float
    inverter_channels: dict[int, list[str]]


async def async_read_solar_settings(
    client: EnecessModbusClient, device_indices: list[int]
) -> SolarSettings:
    """Read host parameters and requested meter flags without an online gate."""
    for device_index in device_indices:
        validate_device_index(device_index)
    return await _async_read_solar_settings(client, dict.fromkeys(device_indices))


async def _async_read_solar_settings(
    client: EnecessModbusClient, device_indices: Iterable[int]
) -> SolarSettings:
    parameters = await client.read_holding_registers(5000, 3)
    inverter_channels = {}
    for device_index in device_indices:
        flags = await client.read_holding_registers(2200 + 10 * device_index, 10)
        inverter_channels[device_index] = [
            channel
            for channel, value in zip(_INVERTER_CHANNELS, flags.registers, strict=True)
            if value == 1
        ]
    return SolarSettings(
        capacity=decode_int32_word_swap(parameters.registers[:2], signed=False),
        temperature_coefficient=decode_int16(parameters.registers[2:]) / 1000,
        inverter_channels=inverter_channels,
    )


async def async_write_solar_settings(
    client: EnecessModbusClient,
    desired: SolarSettings,
    *,
    on_change: Callable[[], None] | None = None,
) -> dict[str, str]:
    """Report the first verified change even when other fields fail to save."""
    if not isinstance(desired, SolarSettings):
        raise TypeError("desired must be SolarSettings")
    if (
        type(desired.capacity) is not int
        or not 0 <= desired.capacity <= CONF_ECOMAIN_SOLAR_CAPACITY_MAX
    ):
        raise ValueError(
            f"capacity must be an integer from 0 to {CONF_ECOMAIN_SOLAR_CAPACITY_MAX}"
        )
    if type(desired.temperature_coefficient) not in (int, float):
        raise ValueError("temperature_coefficient must be numeric")
    coefficient = Decimal(str(desired.temperature_coefficient)) * 1000
    if (
        not coefficient.is_finite()
        or coefficient != coefficient.to_integral_value()
        or not -32768 <= coefficient <= 32767
    ):
        raise ValueError("temperature_coefficient must fit Int16 at precision 0.001")
    if not isinstance(desired.inverter_channels, dict):
        raise TypeError("inverter_channels must be a device-to-channel mapping")
    for device_index, channels in desired.inverter_channels.items():
        validate_device_index(device_index)
        if not isinstance(channels, list) or any(
            channel not in _INVERTER_CHANNELS for channel in channels
        ):
            raise ValueError("Inverter channels must be strings from 1 to 10")

    fields = [
        "capacity",
        "temperature_coefficient",
        *(
            f"inverter_channels_{device_index}"
            for device_index in desired.inverter_channels
        ),
    ]
    try:
        current = await _async_read_solar_settings(client, desired.inverter_channels)
    except IO_ERRORS:
        return dict.fromkeys(fields, "write_failed")

    writes = []
    if desired.capacity != current.capacity:
        writes.append(
            ("capacity", 5000, [desired.capacity & 0xFFFF, desired.capacity >> 16])
        )
    if desired.temperature_coefficient != current.temperature_coefficient:
        writes.append(("temperature_coefficient", 5002, [int(coefficient) & 0xFFFF]))
    writes.extend(
        (
            f"inverter_channels_{device_index}",
            2200 + 10 * device_index + offset,
            [int(channel in channels)],
        )
        for device_index, channels in desired.inverter_channels.items()
        for offset, channel in enumerate(_INVERTER_CHANNELS)
        if (channel in channels) != (channel in current.inverter_channels[device_index])
    )
    errors = {}
    for field, address, values in writes:
        error = await async_write_verified(client, address, values)
        if error is None:
            if on_change is not None:
                on_change()
                on_change = None
        elif errors.get(field) != "write_failed":
            errors[field] = error
    return errors
