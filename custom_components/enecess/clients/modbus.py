"""Serialize ecoMain Modbus requests and decode its register byte order."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass

from pymodbus import ModbusException
from pymodbus.client import AsyncModbusTcpClient

from ..const import (
    CONF_ECOMAIN_UNIT_ID,
    CONF_LOCAL_RECONNECT_DELAY,
    CONF_LOCAL_RECONNECT_DELAY_MAX,
    CONF_LOCAL_REQUEST_RETRIES,
    CONF_LOCAL_REQUEST_TIMEOUT,
)


@dataclass
class ModbusReadResult:
    """Expose the validated register payload returned by a read."""

    registers: list[int]


def _registers_to_bytes(registers: list[int]) -> bytes:
    # Each register is 16-bit; Modbus register is big-endian.
    return b"".join(int(r & 0xFFFF).to_bytes(2, "big") for r in registers)


def decode_int16(registers: list[int], *, signed: bool = True) -> int:
    """Decode one big-endian 16-bit register."""
    raw = _registers_to_bytes(registers[:1])
    return int.from_bytes(raw, byteorder="big", signed=signed)


def decode_int32_word_swap(registers: list[int], *, signed: bool = True) -> int:
    """Decode two registers transmitted least-significant word first."""
    raw = _registers_to_bytes(list(reversed(registers[:2])))
    return int.from_bytes(raw, byteorder="big", signed=signed)


def decode_int64_word_swap(registers: list[int], *, signed: bool = True) -> int:
    """Decode four registers transmitted least-significant word first."""
    raw = _registers_to_bytes(list(reversed(registers[:4])))
    return int.from_bytes(raw, byteorder="big", signed=signed)


class EnecessModbusClient:
    """Own one TCP connection and serialize requests to the device."""

    def __init__(self, host: str, port: int) -> None:
        """Initialize a target without opening a network connection."""
        self._host = host
        self._port = port
        self._client: AsyncModbusTcpClient | None = None
        self._lock = asyncio.Lock()
        self._shutdown_requested = False
        self._requests: set[asyncio.Task[object]] = set()

    async def async_connect(self) -> None:
        """Connect on demand, reusing an established connection."""
        if self._shutdown_requested:
            raise asyncio.CancelledError
        if self._client is not None and self._client.connected:
            return
        if self._client is None:
            self._client = AsyncModbusTcpClient(
                host=self._host,
                port=self._port,
                timeout=CONF_LOCAL_REQUEST_TIMEOUT,
                retries=CONF_LOCAL_REQUEST_RETRIES,
                reconnect_delay=CONF_LOCAL_RECONNECT_DELAY,
                reconnect_delay_max=CONF_LOCAL_RECONNECT_DELAY_MAX,
            )
        else:
            # Stop any background reconnect before starting an explicit attempt.
            self._client.close()
        ok = await self._client.connect()
        if not ok:
            raise ConnectionError(f"Failed to connect to {self._host}:{self._port}")

    async def async_close(self) -> None:
        """Close the owned transport and clear its reference."""
        if self._client is None:
            return
        self._client.close()
        self._client = None

    async def async_shutdown(self) -> None:
        """Cancel active and queued requests and permanently release the transport."""
        self._shutdown_requested = True
        current = asyncio.current_task()
        requests = [task for task in self._requests if task is not current]
        for task in requests:
            task.cancel()
        if requests:
            await asyncio.gather(*requests, return_exceptions=True)
        await self.async_close()

    @asynccontextmanager
    async def _connection(self) -> AsyncIterator[AsyncModbusTcpClient]:
        """Serialize requests and preserve cancellation across pymodbus versions."""
        if self._shutdown_requested:
            raise asyncio.CancelledError
        task = asyncio.current_task()
        assert task is not None
        self._requests.add(task)
        try:
            async with self._lock:
                try:
                    await self.async_connect()
                    assert self._client is not None
                    yield self._client
                except asyncio.CancelledError:
                    await self.async_close()
                    raise
                except ModbusException as err:
                    # Some pymodbus versions translate cancellation into an I/O error.
                    if task.cancelling():
                        await self.async_close()
                        raise asyncio.CancelledError from err
                    raise
        finally:
            self._requests.discard(task)

    async def read_holding_registers(
        self, address: int, count: int
    ) -> ModbusReadResult:
        """Read a complete register range from the configured Modbus unit."""
        async with self._connection() as client:
            resp = await client.read_holding_registers(
                address=address, count=count, device_id=CONF_ECOMAIN_UNIT_ID
            )
            if resp is None or resp.isError():
                raise ModbusException(str(resp))
            registers = getattr(resp, "registers", None)
            if (
                not isinstance(registers, list)
                or len(registers) != count
                or any(
                    type(value) is not int or not 0 <= value <= 65535
                    for value in registers
                )
            ):
                raise ModbusException(
                    f"Invalid register response at {address}: {registers!r}"
                )
            return ModbusReadResult(registers=list(registers))

    async def write_register(self, address: int, value: int) -> None:
        """Write one register and require a matching function-06 response echo."""
        # Function 06 assigns an absolute value; a lost reply may cause the
        # library to resend that same value once. Do not add an outer write retry.
        async with self._connection() as client:
            resp = await client.write_register(
                address=address, value=value, device_id=CONF_ECOMAIN_UNIT_ID
            )
            if resp is None or resp.isError():
                raise ModbusException(f"Register write failed at {address}: {resp}")
            registers = getattr(resp, "registers", None)
            if getattr(resp, "address", None) != address or registers != [value]:
                raise ModbusException(
                    f"Invalid register write echo at {address}: {resp}"
                )

    async def write_registers(self, address: int, values: list[int]) -> None:
        """Write a range and require a matching function-16 address/count echo."""
        async with self._connection() as client:
            resp = await client.write_registers(
                address=address, values=values, device_id=CONF_ECOMAIN_UNIT_ID
            )
            if resp is None or resp.isError():
                raise ModbusException(f"Register write failed at {address}: {resp}")
            if getattr(resp, "address", None) != address or getattr(
                resp, "count", None
            ) != len(values):
                raise ModbusException(
                    f"Invalid register write echo at {address}: {resp}"
                )

    async def async_set_target(self, host: str, port: int) -> None:
        """Close the previous transport when discovery changes its target."""
        if host == self._host and port == self._port:
            return
        self._host = host
        self._port = port
        await self.async_close()
