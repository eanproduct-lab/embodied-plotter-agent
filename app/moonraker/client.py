from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
from typing import Any, AsyncIterator

import httpx
import websockets


class MoonrakerError(RuntimeError):
    pass


class MoonrakerClient:
    def __init__(
        self,
        base_url: str,
        websocket_url: str | None = None,
        timeout_s: float = 5.0,
        api_key: str | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.websocket_url = websocket_url or self.base_url.replace("http", "ws", 1) + "/websocket"
        self.headers = {"X-Api-Key": api_key} if api_key else {}
        self.client = httpx.AsyncClient(base_url=self.base_url, timeout=timeout_s, headers=self.headers, transport=transport)

    @classmethod
    def from_config(cls, config: dict[str, Any]) -> "MoonrakerClient":
        api_key = os.getenv(str(config.get("api_key_env", "MOONRAKER_API_KEY")))
        return cls(
            base_url=str(config["base_url"]),
            websocket_url=str(config.get("websocket_url") or "") or None,
            timeout_s=float(config.get("timeout_s", 5)),
            api_key=api_key,
        )

    async def close(self) -> None:
        await self.client.aclose()

    async def _request(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        try:
            response = await self.client.request(method, path, **kwargs)
            response.raise_for_status()
            payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise MoonrakerError(f"Moonraker {method} {path} failed: {exc}") from exc
        if isinstance(payload, dict) and "error" in payload:
            raise MoonrakerError(f"Moonraker error: {payload['error']}")
        return payload.get("result", payload) if isinstance(payload, dict) else {"value": payload}

    async def server_status(self) -> dict[str, Any]:
        return await self._request("GET", "/server/info")

    async def printer_status(self) -> dict[str, Any]:
        return await self._request("GET", "/printer/info")

    async def machine_status(self) -> dict[str, Any]:
        result = await self._request("GET", "/printer/objects/query?toolhead&gcode_move&print_stats&virtual_sdcard")
        return result.get("status", result)

    async def print_progress(self) -> dict[str, Any]:
        return await self._request("GET", "/printer/objects/query?print_stats&virtual_sdcard=progress")

    async def file_list(self, root: str = "gcodes") -> dict[str, Any]:
        return await self._request("GET", "/server/files/list", params={"root": root})

    async def upload_content(self, filename: str, content: str, root: str = "gcodes") -> dict[str, Any]:
        files = {"file": (Path(filename).name, content.encode("utf-8"), "text/x-gcode")}
        data = {"root": root, "path": ""}
        return await self._request("POST", "/server/files/upload", files=files, data=data)

    async def print_start(self, filename: str) -> dict[str, Any]:
        return await self._request("POST", "/printer/print/start", params={"filename": filename})

    async def home_all(self) -> dict[str, Any]:
        """Home every configured axis using one fixed, non-user-supplied command."""
        return await self._request("POST", "/printer/gcode/script", params={"script": "G28"})

    async def pause(self) -> dict[str, Any]:
        return await self._request("POST", "/printer/print/pause")

    async def resume(self) -> dict[str, Any]:
        return await self._request("POST", "/printer/print/resume")

    async def cancel(self) -> dict[str, Any]:
        return await self._request("POST", "/printer/print/cancel")

    async def emergency_stop(self) -> dict[str, Any]:
        return await self._request("POST", "/printer/emergency_stop")

    async def events(self, max_events: int | None = None) -> AsyncIterator[dict[str, Any]]:
        count = 0
        headers = list(self.headers.items()) or None
        async with websockets.connect(self.websocket_url, additional_headers=headers, open_timeout=5) as socket:
            request = {
                "jsonrpc": "2.0",
                "method": "printer.objects.subscribe",
                "params": {"objects": {"print_stats": None, "toolhead": ["position"]}},
                "id": 1,
            }
            await socket.send(json.dumps(request))
            async for message in socket:
                yield json.loads(message)
                count += 1
                if max_events is not None and count >= max_events:
                    break


class SimulatedMoonraker:
    def __init__(self) -> None:
        self.connected = True
        self.klippy_state = "ready"
        self.print_state = "standby"
        self.progress = 0.0
        self.files: dict[str, str] = {}
        self.active_filename: str | None = None

    async def close(self) -> None:
        return None

    async def server_status(self) -> dict[str, Any]:
        if not self.connected:
            raise MoonrakerError("simulated Moonraker disconnected")
        return {"klippy_connected": True, "klippy_state": self.klippy_state, "moonraker_version": "simulated-1.0"}

    async def printer_status(self) -> dict[str, Any]:
        if not self.connected:
            raise MoonrakerError("simulated Moonraker disconnected")
        return {"state": self.klippy_state, "state_message": "simulated printer", "hostname": "demo"}

    async def machine_status(self) -> dict[str, Any]:
        return {
            "toolhead": {"homed_axes": "xyz", "position": [0.0, 0.0, 18.0, 0.0]},
            "print_stats": {"state": self.print_state, "filename": self.active_filename},
            "virtual_sdcard": {"progress": self.progress},
        }

    async def print_progress(self) -> dict[str, Any]:
        return {
            "status": {
                "print_stats": {"state": self.print_state, "filename": self.active_filename},
                "virtual_sdcard": {"progress": self.progress},
            }
        }

    async def file_list(self, root: str = "gcodes") -> dict[str, Any]:
        return {"root": root, "files": [{"path": name, "size": len(value)} for name, value in sorted(self.files.items())]}

    async def upload_content(self, filename: str, content: str, root: str = "gcodes") -> dict[str, Any]:
        if not self.connected:
            raise MoonrakerError("simulated upload failed: disconnected")
        self.files[filename] = content
        return {"item": {"path": filename, "root": root}, "print_started": False}

    async def print_start(self, filename: str) -> dict[str, Any]:
        if self.klippy_state != "ready" or filename not in self.files:
            raise MoonrakerError("simulated printer is not ready or file is missing")
        self.active_filename = filename
        self.print_state = "printing"
        self.progress = 0.0
        return {"started": filename}

    async def home_all(self) -> dict[str, Any]:
        return {"homed_axes": "xyz", "simulated": True}

    async def pause(self) -> dict[str, Any]:
        if self.print_state == "printing":
            self.print_state = "paused"
        return {"state": self.print_state}

    async def resume(self) -> dict[str, Any]:
        if self.print_state == "paused":
            self.print_state = "printing"
        return {"state": self.print_state}

    async def cancel(self) -> dict[str, Any]:
        self.print_state = "cancelled"
        return {"state": self.print_state}

    async def emergency_stop(self) -> dict[str, Any]:
        self.klippy_state = "shutdown"
        self.print_state = "cancelled"
        return {"state": "shutdown"}

    async def play(self, steps: int = 6) -> AsyncIterator[dict[str, Any]]:
        for index in range(steps):
            if self.print_state != "printing":
                break
            self.progress = index / max(1, steps - 1)
            await asyncio.sleep(0)
            yield {"print_state": self.print_state, "progress": self.progress}
        if self.print_state == "printing":
            self.print_state = "complete"
