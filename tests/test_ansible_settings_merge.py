import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
SCRIPT = ROOT / "ansible" / "files" / "settings_merge.py"
FIXED = ROOT / "installer" / "fixed_settings.json"


@pytest.fixture
def run_merge(tmp_path, monkeypatch, capsys):
    spec = importlib.util.spec_from_file_location("settings_merge", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    settings_path = tmp_path / "settings.json"
    additions_path = tmp_path / "additions.json"
    additions_path.write_text(json.dumps({
        "enabledPlugins": {}, "extraKnownMarketplaces": {}, "hooks": [],
        "fixed": json.loads(FIXED.read_text(encoding="utf-8")),
    }), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", [str(SCRIPT), str(settings_path), str(additions_path)])

    def run(settings: dict) -> tuple[str, dict]:
        settings_path.write_text(json.dumps(settings), encoding="utf-8")
        module.main()
        return capsys.readouterr().out.strip(), json.loads(settings_path.read_text(encoding="utf-8"))

    return run


def test_existing_mode_is_overwritten_and_other_values_stay(run_merge):
    status, data = run_merge({
        "permissions": {"defaultMode": "auto", "allow": ["Custom"], "ask": ["Ask"], "deny": ["Deny"]},
        "model": "own-model",
    })

    assert status == "geaendert"
    assert data["permissions"] == {
        "defaultMode": "bypassPermissions", "allow": ["Custom"], "ask": ["Ask"], "deny": ["Deny"],
    }
    assert data["skipDangerousModePermissionPrompt"] is True
    assert data["model"] == "own-model"


def test_rerun_reports_no_change(run_merge):
    _, first = run_merge({})

    status, second = run_merge(first)

    assert status == "unveraendert"
    assert second == first


def test_playbook_passes_the_fixed_settings_file():
    playbook = (ROOT / "ansible" / "site.yml").read_text(encoding="utf-8")

    assert "/../installer/fixed_settings.json" in playbook
