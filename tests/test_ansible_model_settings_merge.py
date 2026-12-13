import base64
import importlib.util
import json
import os
import shlex
import stat
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
SCRIPT = ROOT / "ansible" / "files" / "model_settings_merge.py"
MANAGED = ["qwen", "gemma"]
SOURCE = {
    "version": 1,
    "models": {"qwen": {"temperature": 0.6}, "gemma": {"temperature": 1.0}, "author-only": {"temperature": 0.1}},
}


@pytest.fixture
def run_merge(tmp_path, monkeypatch, capsys):
    spec = importlib.util.spec_from_file_location("model_settings_merge", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    target = tmp_path / "model_settings.json"

    def run(source: dict = SOURCE) -> str:
        payload = base64.b64encode(json.dumps(source).encode()).decode()
        monkeypatch.setattr(sys, "argv", [str(SCRIPT), str(target), payload, *MANAGED])
        module.main()
        return capsys.readouterr().out.strip()

    run.target = target
    run.main = module.main
    return run


def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def backups(target: Path) -> list[Path]:
    return list(target.parent.glob("model_settings.json.bak-*"))


def test_foreign_model_and_top_level_key_survive(run_merge):
    run_merge.target.write_text(json.dumps({
        "version": 0,
        "own_key": "bleibt",
        "models": {"other": {"chat_template_kwargs": {"reasoning_effort": "low"}}, "qwen": {"temperature": 0.9}},
    }), encoding="utf-8")

    assert run_merge() == "geaendert"

    assert read(run_merge.target) == {
        "version": 1,
        "own_key": "bleibt",
        "models": {
            "other": {"chat_template_kwargs": {"reasoning_effort": "low"}},
            "qwen": {"temperature": 0.6},
            "gemma": {"temperature": 1.0},
        },
    }
    assert run_merge() == "unveraendert"
    assert len(backups(run_merge.target)) == 1


@pytest.mark.parametrize("broken", ["", "{halb"])
def test_unreadable_target_aborts_with_its_path_and_stays(run_merge, broken):
    run_merge.target.write_text(broken, encoding="utf-8")

    with pytest.raises(SystemExit, match="model_settings.json"):
        run_merge()

    assert run_merge.target.read_text(encoding="utf-8") == broken


def test_empty_models_entry_counts_as_no_models(run_merge):
    run_merge.target.write_text('{"models": null}', encoding="utf-8")

    assert run_merge() == "geaendert"


def test_managed_model_missing_in_source_is_removed(run_merge):
    run_merge.target.write_text(json.dumps({"models": {"gemma": {"temperature": 0.2}}}), encoding="utf-8")

    run_merge({"version": 1, "models": {"qwen": {}}})

    assert read(run_merge.target)["models"] == {"qwen": {}}


def test_missing_target_gets_managed_models_only(run_merge):
    assert run_merge() == "geaendert"

    assert read(run_merge.target) == {
        "version": 1,
        "models": {"qwen": {"temperature": 0.6}, "gemma": {"temperature": 1.0}},
    }
    assert backups(run_merge.target) == []


def test_rerun_leaves_the_file_untouched(run_merge):
    run_merge()
    written_elsewhere = json.dumps(read(run_merge.target), indent=8, sort_keys=True)
    run_merge.target.write_text(written_elsewhere, encoding="utf-8")

    assert run_merge() == "unveraendert"

    assert run_merge.target.read_text(encoding="utf-8") == written_elsewhere
    assert backups(run_merge.target) == []


def test_previous_file_is_backed_up_on_change(run_merge):
    before = json.dumps({"models": {"other": {}}})
    run_merge.target.write_text(before, encoding="utf-8")

    run_merge()

    assert [backup.read_text(encoding="utf-8") for backup in backups(run_merge.target)] == [before]


@pytest.mark.skipif(sys.platform == "win32", reason="Das Skript läuft nur auf dem Ziel-Mac")
def test_file_mode_stays_for_target_and_backup(run_merge):
    run_merge.target.write_text("{}", encoding="utf-8")
    run_merge.target.chmod(0o600)

    run_merge()

    files = [run_merge.target, *backups(run_merge.target)]
    assert [stat.S_IMODE(path.stat().st_mode) for path in files] == [0o600, 0o600]


def test_interrupted_write_keeps_the_previous_file(run_merge, monkeypatch):
    run_merge.target.write_text("{}", encoding="utf-8")

    def interrupted(*args):
        raise OSError("abgebrochen")

    monkeypatch.setattr(os, "replace", interrupted)

    with pytest.raises(OSError):
        run_merge()

    assert run_merge.target.read_text(encoding="utf-8") == "{}"


def test_playbook_arguments_reach_the_script(run_merge, tmp_path, monkeypatch):
    playbook = (ROOT / "ansible" / "site.yml").read_text(encoding="utf-8")
    command = playbook.split("files/model_settings_merge.py", 1)[1].split("args:", 1)[0]
    home = tmp_path / "Zuhause mit Leerzeichen"
    home.mkdir()
    rendered = {
        "{{ (home + '/.omlx/model_settings.json') | quote }}": shlex.quote(str(home / "model_settings.json")),
        "{{ lookup('file', quelle + '/.omlx/model_settings.json') | b64encode }}":
            base64.b64encode(json.dumps(SOURCE).encode()).decode(),
        "{{ omlx_modelle | map('quote') | join(' ') }}": " ".join(MANAGED),
    }
    for expression, value in rendered.items():
        assert expression in command
        command = command.replace(expression, value)
    monkeypatch.setattr(sys, "argv", [str(SCRIPT), *shlex.split(command)])

    run_merge.main()

    assert list(read(home / "model_settings.json")["models"]) == MANAGED
