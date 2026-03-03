"""Tests for the CLI entry point."""

from unittest.mock import patch

import pytest
from typer.testing import CliRunner

from workflow_ace_step.cli import app

runner = CliRunner()


class TestCLIHelp:
    def test_main_help(self):
        result = runner.invoke(app, ["--help"])
        assert result.exit_code == 0
        assert "ace-music" in result.output.lower() or "generate" in result.output.lower()

    def test_generate_help(self):
        result = runner.invoke(app, ["generate", "--help"])
        assert result.exit_code == 0
        assert "--style" in result.output
        assert "--lyrics" in result.output
        assert "--voice" in result.output

    def test_server_help(self):
        result = runner.invoke(app, ["server", "--help"])
        assert result.exit_code == 0

    def test_references_help(self):
        result = runner.invoke(app, ["references", "--help"])
        assert result.exit_code == 0

    def test_config_help(self):
        result = runner.invoke(app, ["config", "--help"])
        assert result.exit_code == 0


class TestConfigCommands:
    def test_config_show(self):
        with patch("workflow_ace_step.cli.WorkflowConfig") as mock_config:
            mock_config.from_env.return_value = mock_config
            mock_config.acestep_dir = "/tmp"
            mock_config.acestep_port = 8001
            mock_config.acestep_host = "127.0.0.1"
            mock_config.lm_model_path = "acestep-5Hz-lm-4B"
            mock_config.default_variations = 3
            mock_config.default_audio_format = "flac"
            mock_config.reference_library_dir = "/tmp/refs"
            mock_config.output_dir = "/tmp/output"
            result = runner.invoke(app, ["config", "show"])
            assert result.exit_code == 0


class TestReferencesCommands:
    def test_list_empty(self, tmp_path):
        with patch("workflow_ace_step.cli.WorkflowConfig") as mock_config:
            cfg = mock_config.from_env.return_value
            cfg.reference_library_dir = tmp_path
            result = runner.invoke(app, ["references", "list"])
            assert result.exit_code == 0
