import importlib.util
import json
import shlex
import stat
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="Das Skript läuft nur auf dem Ziel-Mac")
SCRIPT = Path(__file__).parent.parent / "ansible" / "files" / "omlx_konfig.py"


@pytest.fixture
def omlx_konfig(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    spec = importlib.util.spec_from_file_location("omlx_konfig", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.SETTINGS.parent.mkdir()
    module.SETTINGS.write_text("{}", encoding="utf-8")
    module.SETTINGS.chmod(0o644)
    return module


def mode(path: Path) -> int:
    return stat.S_IMODE(path.stat().st_mode)


def test_key_files_are_private(omlx_konfig):
    omlx_konfig.main()

    assert mode(omlx_konfig.SETTINGS) == 0o600
    assert mode(omlx_konfig.ZSHENV) == 0o600


def test_rerun_tightens_open_permissions_and_reports_change(omlx_konfig, capsys):
    omlx_konfig.main()
    omlx_konfig.ZSHENV.chmod(0o644)
    capsys.readouterr()

    omlx_konfig.main()

    assert mode(omlx_konfig.ZSHENV) == 0o600
    assert capsys.readouterr().out.strip() == "geaendert"


def test_existing_key_is_quoted_for_the_shell(omlx_konfig):
    api_key = "a'b $(touch x)"
    omlx_konfig.SETTINGS.write_text(json.dumps({"auth": {"api_key": api_key}}), encoding="utf-8")

    omlx_konfig.main()

    export_line = omlx_konfig.ZSHENV.read_text(encoding="utf-8").splitlines()[-1]
    assert shlex.split(export_line) == ["export", f"OMLX_API_KEY={api_key}"]


def read_settings(module) -> dict:
    return json.loads(module.SETTINGS.read_text(encoding="utf-8"))


def test_automatic_cache_limit_becomes_fixed_and_other_values_stay(omlx_konfig):
    before = {"cache": {"enabled": True, "ssd_cache_max_size": "auto"}, "server": {"port": 8123}}
    omlx_konfig.SETTINGS.write_text(json.dumps(before), encoding="utf-8")

    omlx_konfig.main()

    settings = read_settings(omlx_konfig)
    assert settings["cache"] == {"enabled": True, "ssd_cache_max_size": "200GB"}
    assert settings["server"] == {"port": 8123}


def test_previous_settings_are_backed_up_privately_only_on_change(omlx_konfig):
    omlx_konfig.main()
    omlx_konfig.main()

    backups = list(omlx_konfig.SETTINGS.parent.glob("settings.json.bak-*"))
    assert [backup.read_text(encoding="utf-8") for backup in backups] == ["{}"]
    assert mode(backups[0]) == 0o600


def test_equally_valued_key_line_in_other_quoting_stays(omlx_konfig, capsys):
    omlx_konfig.main()
    api_key = read_settings(omlx_konfig)["auth"]["api_key"]
    line = f'export OMLX_API_KEY="{api_key}"\n'
    omlx_konfig.ZSHENV.write_text(line, encoding="utf-8")
    capsys.readouterr()

    omlx_konfig.main()

    assert omlx_konfig.ZSHENV.read_text(encoding="utf-8") == line
    assert capsys.readouterr().out.strip() == "unveraendert"


def test_new_key_is_marked_for_the_first_restart_only(omlx_konfig):
    omlx_konfig.main()
    assert omlx_konfig.NEW_KEY_MARKER.name == "schluessel-neu"
    assert omlx_konfig.NEW_KEY_MARKER.exists()

    omlx_konfig.NEW_KEY_MARKER.unlink()
    omlx_konfig.main()

    assert not omlx_konfig.NEW_KEY_MARKER.exists()


def test_broken_key_line_is_replaced(omlx_konfig):
    omlx_konfig.ZSHENV.write_text('export OMLX_API_KEY="offen\n', encoding="utf-8")

    omlx_konfig.main()

    api_key = read_settings(omlx_konfig)["auth"]["api_key"]
    export_line = omlx_konfig.ZSHENV.read_text(encoding="utf-8").splitlines()[-1]
    assert shlex.split(export_line) == ["export", f"OMLX_API_KEY={api_key}"]
