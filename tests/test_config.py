"""Tests for configuration loading and validation."""

from pathlib import Path

import pytest

from workflow_ace_step.config import WorkflowConfig


def test_default_values():
    config = WorkflowConfig(acestep_dir=Path("/tmp/ACE-Step-1.5"))
    assert config.acestep_port == 8001
    assert config.acestep_host == "127.0.0.1"
    assert config.lm_model_path == "acestep-5Hz-lm-4B"
    assert config.default_variations == 3
    assert config.default_audio_format == "flac"
    assert config.generation_timeout_s == 600
    assert config.lm_batch_chunk_size == 256


def test_validate_missing_acestep_dir():
    config = WorkflowConfig(acestep_dir=Path("/nonexistent/path"))
    errors = config.validate()
    assert any("acestep_dir" in e.lower() for e in errors)


def test_validate_invalid_port():
    config = WorkflowConfig(acestep_dir=Path("/tmp"), acestep_port=99999)
    errors = config.validate()
    assert any("port" in e.lower() for e in errors)


def test_validate_invalid_variations():
    config = WorkflowConfig(acestep_dir=Path("/tmp"), default_variations=0)
    errors = config.validate()
    assert any("variation" in e.lower() for e in errors)


def test_validate_valid_config(tmp_path):
    acestep_dir = tmp_path / "ACE-Step-1.5"
    acestep_dir.mkdir()
    config = WorkflowConfig(acestep_dir=acestep_dir)
    errors = config.validate()
    assert errors == []


def test_load_from_env(tmp_path, monkeypatch):
    acestep_dir = tmp_path / "ACE-Step-1.5"
    acestep_dir.mkdir()
    monkeypatch.setenv("ACESTEP_DIR", str(acestep_dir))
    monkeypatch.setenv("ACESTEP_PORT", "9001")
    monkeypatch.setenv("DEFAULT_VARIATIONS", "5")
    monkeypatch.setenv("LM_MODEL_PATH", "acestep-5Hz-lm-1.7B")

    config = WorkflowConfig.from_env()
    assert config.acestep_dir == acestep_dir
    assert config.acestep_port == 9001
    assert config.default_variations == 5
    assert config.lm_model_path == "acestep-5Hz-lm-1.7B"


def test_load_from_toml(tmp_path):
    acestep_dir = tmp_path / "ACE-Step-1.5"
    acestep_dir.mkdir()
    toml_content = f"""
[server]
acestep_dir = "{acestep_dir}"
port = 9002
lm_model = "acestep-5Hz-lm-0.6B"

[workflow]
default_variations = 2

[performance]
generation_timeout = 300
"""
    toml_file = tmp_path / "config.toml"
    toml_file.write_text(toml_content)

    config = WorkflowConfig.from_toml(toml_file)
    assert config.acestep_dir == acestep_dir
    assert config.acestep_port == 9002
    assert config.default_variations == 2
    assert config.lm_model_path == "acestep-5Hz-lm-0.6B"
    assert config.generation_timeout_s == 300


def test_base_url_property():
    config = WorkflowConfig(acestep_dir=Path("/tmp"))
    assert config.base_url == "http://127.0.0.1:8001"


def test_env_overrides_toml(tmp_path, monkeypatch):
    acestep_dir = tmp_path / "ACE-Step-1.5"
    acestep_dir.mkdir()
    toml_content = f"""
[server]
acestep_dir = "{acestep_dir}"
port = 9002
"""
    toml_file = tmp_path / "config.toml"
    toml_file.write_text(toml_content)
    monkeypatch.setenv("ACESTEP_PORT", "7777")

    config = WorkflowConfig.from_toml(toml_file)
    config_env = WorkflowConfig.from_env()
    # env should have port 7777, toml should have 9002
    assert config.acestep_port == 9002
    assert config_env.acestep_port == 7777
