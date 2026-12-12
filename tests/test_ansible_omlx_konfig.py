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
