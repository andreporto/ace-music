"""ACE-Step server lifecycle management."""

from __future__ import annotations

import asyncio
import os
import signal
from pathlib import Path

import httpx

from workflow_ace_step.models import ServerStatus


class ServerManager:
    """Manages the ACE-Step API server process."""

    def __init__(
        self,
        acestep_dir: Path,
        port: int = 8001,
        host: str = "127.0.0.1",
        lm_model_path: str = "acestep-5Hz-lm-4B",
        api_key: str = "local-dev-key",
        startup_timeout: int = 120,
    ):
        self.acestep_dir = acestep_dir
        self.port = port
        self.host = host
        self.lm_model_path = lm_model_path
        self.api_key = api_key
        self.startup_timeout = startup_timeout
        self._process: asyncio.subprocess.Process | None = None

    async def start(self) -> bool:
        """
        Start the ACE-Step API server.

        Returns True if server started successfully.
        """
        if await self._check_health():
            return True  # Already running

        env = self._build_env()

        self._process = await asyncio.create_subprocess_exec(
            "uv",
            "run",
            "acestep-api",
            cwd=str(self.acestep_dir),
            env={**os.environ, **env},
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        # Poll for health
        for _ in range(self.startup_timeout):
            if await self._check_health():
                return True
            await asyncio.sleep(1.0)

        return False

    async def stop(self) -> bool:
        """Stop the server gracefully."""
        if self._process is None:
            return True

        try:
            self._process.send_signal(signal.SIGTERM)
            try:
                await asyncio.wait_for(self._process.wait(), timeout=10.0)
            except asyncio.TimeoutError:
                self._process.kill()
                await self._process.wait()
        except ProcessLookupError:
            pass

        self._process = None
        return True

    async def status(self) -> ServerStatus:
        """Get current server status."""
        is_healthy = await self._check_health()
        pid = None
        if self._process and self._process.returncode is None:
            pid = self._process.pid

        return ServerStatus(
            is_running=is_healthy,
            pid=pid,
            port=self.port,
            model_loaded=self.lm_model_path if is_healthy else None,
        )

    async def ensure_running(self) -> bool:
        """Start server if not already running."""
        if await self._check_health():
            return True
        return await self.start()

    async def _check_health(self) -> bool:
        """Check if server responds to health check."""
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(f"http://{self.host}:{self.port}/health")
                return response.status_code == 200
        except (httpx.ConnectError, httpx.TimeoutException):
            return False

    def _build_env(self) -> dict[str, str]:
        """Build environment variables for the server process."""
        return {
            "LM_MODEL_PATH": self.lm_model_path,
            "PORT": str(self.port),
            "SERVER_NAME": self.host,
            "ACESTEP_API_KEY": self.api_key,
            "LANGUAGE": "en",
        }
