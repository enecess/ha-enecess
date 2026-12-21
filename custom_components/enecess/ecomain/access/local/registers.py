"""Shared Modbus register operations for ecoMain commissioning."""

from pymodbus import ModbusException

from ....clients.modbus import EnecessModbusClient

IO_ERRORS = (ModbusException, OSError, TimeoutError)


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
