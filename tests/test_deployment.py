from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from app.config import PROJECT_ROOT, load_all_config
from app.deployment_config import render_klipperscreen_printer


def test_atol_configuration_generation() -> None:
    rendered = render_klipperscreen_printer("Orange Pi Plotter", "10.156.148.6", 7125)
    assert rendered == (
        "[printer Orange Pi Plotter]\n"
        "moonraker_host: 10.156.148.6\n"
        "moonraker_port: 7125\n"
        "moonraker_ssl: False\n"
    )
    with pytest.raises(ValueError):
        render_klipperscreen_printer("bad]name", "10.156.148.6")
    with pytest.raises(ValueError):
        render_klipperscreen_printer("Plotter", "host; shutdown")


def test_deployment_configuration_and_units_are_safe() -> None:
    config = load_all_config()
    assert config["moonraker"]["simulated"] is True
    assert config["plotter"]["machine"]["canvas_transform_calibrated"] is False
    assert config["plotter"]["tool"]["draw_mode_command"] == "DRAW_MODE_ON"
    for path in (PROJECT_ROOT / "config").glob("*.yaml"):
        assert isinstance(yaml.safe_load(path.read_text(encoding="utf-8")), dict)
    for path in (PROJECT_ROOT / "deployment" / "systemd").glob("*.service"):
        content = path.read_text(encoding="utf-8")
        assert "User=@USER@" in content and "Group=@GROUP@" in content
        assert "NoNewPrivileges=true" in content
        assert "PHYSICAL_EXECUTION_ENABLED=true" not in content
        if path.name == "plotter-agent.service":
            assert "TimeoutStopSec=15" in content and "KillMode=mixed" in content


def test_deployment_scripts_default_to_dry_run_and_contain_no_credentials() -> None:
    scripts = list((PROJECT_ROOT / "deployment").rglob("*.sh"))
    assert scripts
    combined = "\n".join(path.read_text(encoding="utf-8") for path in scripts)
    assert "Password_1" not in combined
    assert "Acc: orangepi" not in combined
    assert "OPENAI_API_KEY=" not in combined
    assert "APPLY=false" in combined
    assert "--apply" in combined
    assert "rm -rf" not in combined
    assert (PROJECT_ROOT / "deployment" / "atol" / "restore_atol.sh").is_file()
    assert (PROJECT_ROOT / "deployment" / "orangepi" / "rollback.sh").is_file()
