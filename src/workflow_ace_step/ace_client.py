"""HTTP client for the ACE-Step local API server."""

from __future__ import annotations

import time
from pathlib import Path

import httpx

from workflow_ace_step.models import GenerationResult, ServerStatus


class ACEClient:
    """Async client for communicating with the ACE-Step REST API."""

    def __init__(
        self,
        base_url: str = "http://localhost:8001",
        api_key: str | None = None,
        timeout: float = 600.0,
    ):
        headers = {}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"

        self._client = httpx.AsyncClient(
            base_url=base_url,
            timeout=timeout,
            headers=headers,
        )

    async def health_check(self) -> ServerStatus:
        """Check if the ACE-Step server is running and responsive."""
        try:
            response = await self._client.get("/health")
            if response.status_code == 200:
                data = response.json()
                return ServerStatus(
                    is_running=True,
                    model_loaded=data.get("model"),
                    port=int(str(self._client.base_url).split(":")[-1].rstrip("/")),
                )
            return ServerStatus(is_running=False)
        except (httpx.ConnectError, httpx.TimeoutException):
            return ServerStatus(is_running=False)

    async def generate(self, payload: dict) -> GenerationResult:
        """
        Send a generation request to the ACE-Step API.

        Args:
            payload: JSON payload with generation parameters.

        Returns:
            GenerationResult with audio path and metadata.

        Raises:
            RuntimeError: If generation fails.
        """
        start = time.monotonic()
        response = await self._client.post("/generate", json=payload)

        if response.status_code != 200:
            error_detail = ""
            try:
                error_detail = response.json().get("error", response.text)
            except Exception:
                error_detail = response.text
            raise RuntimeError(
                f"ACE-Step generation failed (HTTP {response.status_code}): {error_detail}"
            )

        data = response.json()
        elapsed = time.monotonic() - start

        return GenerationResult(
            audio_path=Path(data["audio_path"]),
            generation_time_seconds=data.get("generation_time", elapsed),
            seed_used=data.get("seed", payload.get("seeds", [0])[0]),
            model_metadata=data,
        )

    async def generate_batch(self, payloads: list[dict]) -> list[GenerationResult]:
        """Generate multiple variations sequentially."""
        results = []
        for payload in payloads:
            result = await self.generate(payload)
            results.append(result)
        return results

    async def close(self) -> None:
        """Close the HTTP client."""
        await self._client.aclose()
