"""Shared Modbus register operations for ecoMain polling and commissioning."""

from __future__ import annotations

from typing import TYPE_CHECKING

from pymodbus import ModbusException

from ....clients.modbus import (
    EnecessModbusClient,
    decode_int16,
    decode_int32_word_swap,
    decode_int64_word_swap,
)

if TYPE_CHECKING:
    from ...model import RegisterSpec

IO_ERRORS = (ModbusException, OSError, TimeoutError)
_MAX_READ_REGISTERS = 125
# Half-open windows where a read can include unselected meter registers.
_METER_READ_WINDOWS = (
    (0, 352),
    (352, 704),
    (704, 880),
    (900, 988),
    (1000, 1088),
    (1100, 1188),
    (1200, 1329),
    (1400, 1401),
)


def build_read_blocks(specs: list[RegisterSpec]) -> list[tuple[int, int]]:
    """Minimize requests, then registers, while reading each complete value."""
    intervals = sorted(
        {
            (spec.address, spec.regs)
            for spec in specs
            if spec.address is not None and spec.regs is not None
        }
    )
    costs = [(0, 0)] * (len(intervals) + 1)
    next_indices = [0] * len(intervals)
    for index in range(len(intervals) - 1, -1, -1):
        start, width = intervals[index]
        if not 1 <= width <= _MAX_READ_REGISTERS:
            raise ValueError(f"Unsupported register count: {width}")
        window_end = next(
            (end for lower, end in _METER_READ_WINDOWS if lower <= start < end),
            None,
        )
        limit = start + _MAX_READ_REGISTERS
        if window_end is not None:
            limit = min(limit, window_end)

        end = start + width
        next_index = index + 1
        requests, registers = costs[next_index]
        best_cost = (requests + 1, registers + width)
        for last in range(index + 1, len(intervals)):
            address, width = intervals[last]
            # Outside the meter windows, including solar, values must be adjacent.
            if address + width > limit or (window_end is None and address != end):
                break
            end = address + width
            requests, registers = costs[last + 1]
            cost = (requests + 1, registers + end - start)
            # Candidates grow in order, so ties favor the longest first block.
            if cost <= best_cost:
                best_cost = cost
                next_index = last + 1
        costs[index] = best_cost
        next_indices[index] = next_index

    blocks = []
    index = 0
    while index < len(intervals):
        start, _ = intervals[index]
        index = next_indices[index]
        address, width = intervals[index - 1]
        blocks.append((start, address + width - start))
    return blocks


def decode_registers(
    specs: list[RegisterSpec], registers: dict[int, int]
) -> dict[str, float]:
    """Decode each physical measurement using its width, sign and scale."""
    out: dict[str, float] = {}
    for spec in specs:
        if spec.address is None or spec.regs is None:
            continue
        regs = [registers[spec.address + i] for i in range(spec.regs)]
        if spec.regs == 1:
            raw = decode_int16(regs, signed=spec.signed)
        elif spec.regs == 2:
            raw = decode_int32_word_swap(regs, signed=spec.signed)
        elif spec.regs == 4:
            raw = decode_int64_word_swap(regs, signed=spec.signed)
        else:
            raise ValueError(f"Unsupported register count: {spec.regs}")
        out[spec.key] = float(raw) * spec.scale
    return out


def validate_device_index(device_index: int) -> None:
    """Accept the host and three meter indices only."""
    if type(device_index) is not int or not 0 <= device_index <= 3:
        raise ValueError("device_index must be an integer from 0 to 3")


async def async_write_verified(
    client: EnecessModbusClient, address: int, values: list[int]
) -> str | None:
    """Write an absolute value once and distinguish write from readback failure."""
    try:
        if len(values) == 1:
            await client.write_register(address, values[0])
        else:
            await client.write_registers(address, values)
    except IO_ERRORS:
        return "write_failed"
    try:
        actual = await client.read_holding_registers(address, len(values))
        if actual.registers != values:
            return "verify_failed"
    except IO_ERRORS:
        return "verify_failed"
    return None
