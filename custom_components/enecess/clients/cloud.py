"""Authenticate and exchange validated payloads with the enecess cloud API."""

import asyncio
from dataclasses import dataclass
from typing import Any, TypeVar

import aiohttp

from ..const import CONF_CLOUD_RETRY_DELAY, CONST_CLOUD_HEADER_TOKEN

_PayloadT = TypeVar("_PayloadT", dict, list)


class EnecessAuthError(Exception):
    """Authentication failed (token invalid/expired, bad credentials, etc.)."""


class EnecessApiError(Exception):
    """API request failed."""


class _TransientApiError(EnecessApiError):
    """A transport failure that permits one retry of a read-only operation."""


def ecosub_index(hardware_number: str) -> int | None:
    """Return the device index encoded in a cloud ecoSub serial."""
    suffix = hardware_number.rsplit("_", maxsplit=1)[-1]
    if not suffix.isdecimal():
        return None
    try:
        return int(suffix)
    except ValueError:
        return None


@dataclass
class EnecessApi:
    """Wrap authenticated cloud requests and validate response envelopes."""

    session: aiohttp.ClientSession
    base_url: str

    def _url(self, path: str) -> str:
        return f"{self.base_url.rstrip('/')}{path}"

    async def _json(self, resp: aiohttp.ClientResponse) -> dict[str, Any]:
        try:
            data = await resp.json(content_type=None)
        except (ValueError, TypeError) as err:
            raise EnecessApiError("Invalid cloud JSON response") from err
        if not isinstance(data, dict):
            raise EnecessApiError("Invalid cloud response")
        return data

    async def _request_payload(
        self,
        method: str,
        path: str,
        expected_type: type[_PayloadT],
        *,
        retry_read: bool = False,
        **request_kwargs: Any,
    ) -> _PayloadT:
        """Retry only explicitly read-only operations after transient failures."""
        try:
            return await self._request_payload_once(
                method, path, expected_type, **request_kwargs
            )
        except _TransientApiError:
            if not retry_read:
                raise
        # The failed response is closed before waiting or sending another request.
        await asyncio.sleep(CONF_CLOUD_RETRY_DELAY)
        return await self._request_payload_once(
            method, path, expected_type, **request_kwargs
        )

    async def _request_payload_once(
        self,
        method: str,
        path: str,
        expected_type: type[_PayloadT],
        *,
        login: bool = False,
        **request_kwargs: Any,
    ) -> _PayloadT:
        """Validate transport status and the API envelope without echoing secrets."""
        try:
            async with getattr(self.session, method)(
                self._url(path), **request_kwargs
            ) as resp:
                if resp.status in (401, 403):
                    raise EnecessAuthError("Cloud authentication failed")
                if resp.status in (502, 503, 504):
                    raise _TransientApiError("Cloud service temporarily unavailable")
                if not 200 <= resp.status < 300:
                    raise EnecessApiError("Cloud HTTP request failed")
                data = await self._json(resp)
        except aiohttp.ClientSSLError as err:
            raise EnecessApiError("Cloud TLS connection failed") from err
        except (
            aiohttp.ClientConnectionError,
            aiohttp.ClientPayloadError,
            TimeoutError,
            OSError,
        ) as err:
            raise _TransientApiError("Cloud connection failed") from err
        except aiohttp.ClientError as err:
            raise EnecessApiError("Cloud connection failed") from err
        status = data.get("status")
        if status in (401, 403) or (login and status in (400, 422)):
            raise EnecessAuthError("Cloud authentication failed")
        if status != 200:
            raise EnecessApiError("Cloud API request failed")
        payload = data.get("data")
        if payload is None and not login and expected_type is dict:
            return expected_type()
        if not isinstance(payload, expected_type):
            raise EnecessApiError("Invalid cloud response data")
        return payload

    async def _request_data(
        self,
        method: str,
        path: str,
        token: str,
        *,
        timeout: int,
        **request_kwargs: Any,
    ) -> dict[str, Any]:
        """Send an authenticated request and return successful business data."""
        return await self._request_payload(
            method,
            path,
            dict,
            headers={CONST_CLOUD_HEADER_TOKEN: token},
            timeout=timeout,
            **request_kwargs,
        )

    async def generate_token(self, username: str, password: str) -> str:
        """Exchange account credentials for a validated access token."""
        payload = {"username": username, "password": password}
        data = await self._request_payload(
            "post",
            "/pb/generate/token/",
            dict,
            login=True,
            json=payload,
            timeout=20,
        )
        token = data.get("token")
        if not isinstance(token, str) or not token:
            raise EnecessApiError("Invalid cloud token response")
        return token

    async def get_hardware_list(
        self, token: str, hardware_type: int, parent_id: int | None = None, **kwargs
    ) -> list[dict[str, Any]]:
        """List cloud devices matching the requested type and parent."""
        params: dict[str, str] = {"hardware_type": str(hardware_type)}
        if parent_id is not None:
            params["parent_id"] = str(parent_id)
        params.update({k: str(v) for k, v in kwargs.items()})

        records = await self._request_payload(
            "get",
            "/api/v1/hardware/",
            list,
            retry_read=True,
            headers={CONST_CLOUD_HEADER_TOKEN: token},
            params=params,
            timeout=20,
        )
        devices = []
        for record in records:
            if not isinstance(record, dict):
                continue
            serial = record.get("hardware_number")
            if not isinstance(serial, str) or not serial.strip():
                continue
            if hardware_type == 0:
                hardware_id = record.get("id")
                if isinstance(hardware_id, bool) or not isinstance(
                    hardware_id, (int, str, float)
                ):
                    continue
                if isinstance(hardware_id, float) and not hardware_id.is_integer():
                    continue
                try:
                    int(hardware_id)
                except ValueError:
                    continue
            elif hardware_type == 1 and ecosub_index(serial) is None:
                continue
            devices.append(record)
        if records and not devices:
            raise EnecessApiError("Invalid cloud hardware list")
        return devices

    async def get_passageway(self, token: str, hardware_number: str) -> dict[str, Any]:
        """Read ecoMain channel measurements for one hardware serial."""
        return await self._request_data(
            "get",
            "/api/v1/passageway/get_channel_info/",
            token,
            retry_read=True,
            params={"hardware_number": str(hardware_number)},
            timeout=20,
        )

    async def get_plug_data(self, token: str, hardware_number: str) -> dict[str, Any]:
        """Fetch the latest ecoPlug power and energy measurements."""
        return await self._request_data(
            "get",
            "/api/v1/other/plug/data/",
            token,
            retry_read=True,
            params={"hardware_number": str(hardware_number)},
            timeout=20,
        )

    async def get_plug_state(self, token: str, hardware_number: str) -> dict[str, Any]:
        """Query the current ecoPlug relay configuration."""
        return await self._request_data(
            "post",
            "/api/v1/other/plug/control/",
            token,
            retry_read=True,
            json={
                "instruction": "plug_conf",
                "query_conf": "106",
                "hardware_number": str(hardware_number),
            },
            timeout=15,
        )

    async def control_plug(
        self,
        token: str,
        hardware_number: str,
        is_on: bool,
    ) -> dict[str, Any]:
        """Set the relay state of one ecoPlug device."""
        return await self._request_data(
            "post",
            "/api/v1/other/plug/control/",
            token,
            json={
                "instruction": "on_off",
                "is_on_off": 1 if is_on else 0,
                "hardware_number": str(hardware_number),
            },
            timeout=15,
        )
