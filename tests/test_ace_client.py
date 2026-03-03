"""Tests for ACE-Step API client."""

import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
import pytest

from workflow_ace_step.ace_client import ACEClient
from workflow_ace_step.models import ServerStatus


@pytest.fixture
def client():
    return ACEClient(base_url="http://localhost:8001")


class TestHealthCheck:
    @pytest.mark.asyncio
    async def test_healthy_server(self, client):
        mock_response = httpx.Response(200, json={"status": "ok"})
        with patch.object(
            client._client, "get", new_callable=AsyncMock, return_value=mock_response
        ):
            status = await client.health_check()
            assert status.is_running is True

    @pytest.mark.asyncio
    async def test_unreachable_server(self, client):
        with patch.object(
            client._client,
            "get",
            new_callable=AsyncMock,
            side_effect=httpx.ConnectError("Connection refused"),
        ):
            status = await client.health_check()
            assert status.is_running is False


class TestGenerate:
    @pytest.mark.asyncio
    async def test_successful_generation(self, client, tmp_path):
        output_file = tmp_path / "output.flac"
        output_file.write_bytes(b"fake-flac")

        mock_response = httpx.Response(
            200,
            json={
                "audio_path": str(output_file),
                "seed": 42,
                "generation_time": 30.5,
            },
        )
        with patch.object(
            client._client,
            "post",
            new_callable=AsyncMock,
            return_value=mock_response,
        ):
            result = await client.generate({"task_type": "text2music", "seeds": [42]})
            assert result.seed_used == 42
            assert result.generation_time_seconds == 30.5

    @pytest.mark.asyncio
    async def test_server_error(self, client):
        mock_response = httpx.Response(500, json={"error": "OOM"})
        with patch.object(
            client._client,
            "post",
            new_callable=AsyncMock,
            return_value=mock_response,
        ):
            with pytest.raises(RuntimeError, match="generation failed"):
                await client.generate({"task_type": "text2music", "seeds": [42]})


class TestGenerateBatch:
    @pytest.mark.asyncio
    async def test_batch_sequential(self, client, tmp_path):
        files = []
        for i in range(3):
            f = tmp_path / f"output_{i}.flac"
            f.write_bytes(b"fake-flac")
            files.append(f)

        responses = [
            httpx.Response(
                200, json={"audio_path": str(f), "seed": i * 10, "generation_time": 30.0}
            )
            for i, f in enumerate(files)
        ]
        call_count = 0

        async def mock_post(*args, **kwargs):
            nonlocal call_count
            resp = responses[call_count]
            call_count += 1
            return resp

        with patch.object(client._client, "post", side_effect=mock_post):
            payloads = [{"task_type": "text2music", "seeds": [i * 10]} for i in range(3)]
            results = await client.generate_batch(payloads)
            assert len(results) == 3
            assert call_count == 3


class TestClose:
    @pytest.mark.asyncio
    async def test_close(self, client):
        with patch.object(client._client, "aclose", new_callable=AsyncMock):
            await client.close()
