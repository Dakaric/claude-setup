import ast
import importlib.util
import io
import json
import plistlib
import sys
import urllib.error
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="Das Skript läuft nur auf dem Ziel-Mac")
ANSIBLE = Path(__file__).parent.parent / "ansible"
SCRIPT = ANSIBLE / "files" / "omlx_admin.py"
PLIST = ANSIBLE / "files" / "omlx-cache-leeren.plist.j2"
API_KEY = "omlx-test-key"


class FakeOmlx:
    """Steht für den Opener: merkt sich jeden Aufruf und antwortet wie die Admin-API."""

    def __init__(self):
        self.requests = []
        self.activity = {"total_active_requests": 0, "total_waiting_requests": 0}
        self.refuses = False
        self.rejects_key = False
        self.health_failures = 0
        self.health_checks = 0

    def open(self, request, timeout):
        if isinstance(request, str):
            self.health_checks += 1
            if self.health_checks <= self.health_failures:
                raise urllib.error.URLError(ConnectionRefusedError())
            return io.BytesIO(b"{}")
        self.requests.append((request.get_method(), request.full_url, request.get_header("Authorization")))
        if self.refuses:
            raise urllib.error.URLError(ConnectionRefusedError())
        if self.rejects_key:
            raise urllib.error.HTTPError(request.full_url, 401, "Unauthorized", {}, None)
        if request.get_method() == "POST":
            return io.BytesIO(json.dumps({"status": "ok", "total_deleted": 3}).encode())
        return io.BytesIO(json.dumps({"active_models": self.activity}).encode())


ADMIN = "http://127.0.0.1:8123/admin/api"


@pytest.fixture
def server():
    return FakeOmlx()


@pytest.fixture
def omlx_admin(tmp_path, monkeypatch, server):
    monkeypatch.setenv("HOME", str(tmp_path))
    spec = importlib.util.spec_from_file_location("omlx_admin", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.SETTINGS.parent.mkdir()
    settings = {"auth": {"api_key": API_KEY}, "server": {"port": 8123}}
    module.SETTINGS.write_text(json.dumps(settings), encoding="utf-8")
    module.restarts = []
    monkeypatch.setattr(module, "OPENER", server)
    module.pauses = []
    monkeypatch.setattr(module.time, "sleep", module.pauses.append)
    monkeypatch.setattr(module.subprocess, "run", lambda command, **_: module.restarts.append(command))
    return module


def test_clear_posts_to_the_admin_route_with_the_key(omlx_admin, server, capsys):
    assert omlx_admin.main(["clear"]) == 0

    assert server.requests == [
        ("GET", f"{ADMIN}/activity", f"Bearer {API_KEY}"),
        ("POST", f"{ADMIN}/ssd-cache/clear", f"Bearer {API_KEY}"),
    ]
    output = capsys.readouterr().out
    assert '"status": "ok", "total_deleted": 3' in output
    assert API_KEY not in output


def test_clear_waits_until_omlx_answers(omlx_admin, server):
    server.health_failures = 3

    assert omlx_admin.main(["clear"]) == 0

    assert server.health_checks == 4
    assert server.requests[-1][0] == "POST"


def test_clear_gives_up_after_five_minutes(omlx_admin, server, capsys):
    server.health_failures = 10_000

    assert omlx_admin.main(["clear"]) == 1

    assert sum(omlx_admin.pauses) >= 300
    assert server.requests == []
    assert "Cache nicht geleert: oMLX antwortet nach" in capsys.readouterr().out


def test_clear_skips_while_a_request_runs(omlx_admin, server, capsys):
    server.activity = {"total_active_requests": 1, "total_waiting_requests": 0}

    assert omlx_admin.main(["clear"]) == 0

    assert [method for method, _, _ in server.requests] == ["GET"]
    assert "Cache nicht geleert, oMLX ist beschäftigt" in capsys.readouterr().out


def test_clear_without_key_fails_without_a_request(omlx_admin, server):
    omlx_admin.SETTINGS.write_text("{}", encoding="utf-8")

    assert omlx_admin.main(["clear"]) == 1
    assert server.requests == []


def test_idle_omlx_is_restarted(omlx_admin, server):
    assert omlx_admin.main(["restart"]) == 0

    assert omlx_admin.restarts == [["/opt/homebrew/bin/brew", "services", "restart", "omlx"]]
    assert server.requests == [("GET", f"{ADMIN}/activity", f"Bearer {API_KEY}")]


@pytest.mark.parametrize("activity", [
    {"total_active_requests": 1, "total_waiting_requests": 0},
    {"total_active_requests": 0, "total_waiting_requests": 2},
    {},
])
def test_busy_or_unreadable_activity_blocks_the_restart(omlx_admin, server, capsys, activity):
    server.activity = activity

    assert omlx_admin.main(["restart"]) == 1
    assert omlx_admin.restarts == []
    assert "nicht neu gestartet" in capsys.readouterr().out


def test_stopped_omlx_may_be_started(omlx_admin, server):
    server.refuses = True

    assert omlx_admin.main(["restart"]) == 0
    assert len(omlx_admin.restarts) == 1


def test_freshly_created_key_does_not_block_the_first_restart(omlx_admin, server):
    server.rejects_key = True
    omlx_admin.NEW_KEY_MARKER.touch()

    assert omlx_admin.main(["restart"]) == 0

    assert len(omlx_admin.restarts) == 1
    assert not omlx_admin.NEW_KEY_MARKER.exists()


def test_rejected_known_key_blocks_the_restart(omlx_admin, server):
    server.rejects_key = True

    assert omlx_admin.main(["restart"]) == 1
    assert omlx_admin.restarts == []


@pytest.mark.parametrize("name", ["omlx_admin.py", "omlx_konfig.py", "model_settings_merge.py"])
def test_target_scripts_parse_with_the_python_of_macos(name):
    ast.parse((ANSIBLE / "files" / name).read_text(encoding="utf-8"), feature_version=(3, 9))


def test_plist_runs_the_clear_call_daily_at_four_without_any_key():
    text = PLIST.read_text(encoding="utf-8").replace("{{ home }}", "/home/test")

    agent = plistlib.loads(text.encode())

    assert agent["ProgramArguments"] == [
        "/usr/bin/python3",
        "/home/test/.claude/tools/omlx-cache-leeren/omlx_admin.py",
        "clear",
    ]
    assert agent["StartCalendarInterval"] == {"Hour": 4, "Minute": 0}
    assert agent["RunAtLoad"] is True
    assert "EnvironmentVariables" not in agent
    assert "key" not in agent["Label"] and "Bearer" not in text and "api_key" not in text
