"""Tests for the ACE-Step server manager."""

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from workflow_ace_step.models import ServerStatus
from workflow_ace_step.server_manager import ServerManager


@pytest.fixture
def manager(tmp_path):
    acestep_dir = tmp_path / "ACE-Step-1.5"
    acestep_dir.mkdir()
    return ServerManager(
        acestep_dir=acestep_dir,
        port=8001,
        host="127.0.0.1",
        lm_model_path="acestep-5Hz-lm-4B",
        api_key="test-key",
    )


class TestStatus:
    @pytest.mark.asyncio
    async def test_status_when_not_running(self, manager):
        with patch.object(manager, "_check_health", new_callable=AsyncMock, return_value=False):
            status = await manager.status()
            assert status.is_running is False

    @pytest.mark.asyncio
    async def test_status_when_running(self, manager):
        manager._process = MagicMock()
        manager._process.pid = 1234
        manager._process.returncode = None
        with patch.object(manager, "_check_health", new_callable=AsyncMock, return_value=True):
            status = await manager.status()
            assert status.is_running is True
            assert status.pid == 1234


class TestPortCheck:
    def test_port_in_valid_range(self, manager):
        assert 1 <= manager.port <= 65535

    def test_build_env(self, manager):
        env = manager._build_env()
        assert env["LM_MODEL_PATH"] == "acestep-5Hz-lm-4B"
        assert env["PORT"] == "8001"
        assert env["ACESTEP_API_KEY"] == "test-key"
