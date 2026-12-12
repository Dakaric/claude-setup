#!/usr/bin/env python3
"""Setzt in ~/.omlx/settings.json Modellordner, API-Key und die Obergrenze des SSD-Caches und trägt den Key in ~/.zshenv ein.

Vor jeder Änderung entsteht eine Sicherung neben der settings.json. Ein vorhandener Key bleibt. Der Key erscheint nie in der Ausgabe.
Ausgabe: "geaendert" oder "unveraendert".
"""

import json
import secrets
import shlex
import stat
import sys
from datetime import datetime
from pathlib import Path

HOME = Path.home()
SETTINGS = HOME / ".omlx" / "settings.json"
ZSHENV = HOME / ".zshenv"
# Das laufende oMLX kennt einen neuen Key noch nicht. omlx_admin.py startet es dann trotz 401 neu.
NEW_KEY_MARKER = HOME / ".omlx" / "schluessel-neu"
MODEL_DIR = str(HOME / ".omlx" / "models")
ZSHENV_MARKER = "# oMLX-Schlüssel, eingetragen von claude-setup"
ZSHENV_EXPORT = "export OMLX_API_KEY="
# "auto" nimmt die halbe Platte: oMLX leert den Cache dann praktisch nie.
SSD_CACHE_MAX_SIZE = "200GB"


def restrict_to_owner(path: Path) -> bool:
    if stat.S_IMODE(path.stat().st_mode) == 0o600:
        return False
    path.chmod(0o600)
    return True


def exports_key(line: str, api_key: str) -> bool:
    try:
        return shlex.split(line) == ["export", f"OMLX_API_KEY={api_key}"]
    except ValueError:
        return False


def ensure_zshenv_key(api_key: str) -> bool:
    lines = ZSHENV.read_text(encoding="utf-8").splitlines() if ZSHENV.exists() else []
    exported = [line for line in lines if line.startswith(ZSHENV_EXPORT)]
    if exported and exports_key(exported[-1], api_key):
        return False
    wanted = ZSHENV_EXPORT + shlex.quote(api_key)
    kept = [line for line in lines if not line.startswith(ZSHENV_EXPORT) and line != ZSHENV_MARKER]
    # Erst sperren, dann schreiben: der Key liegt nie in einer offenen Datei.
    ZSHENV.touch(mode=0o600)
    restrict_to_owner(ZSHENV)
    ZSHENV.write_text("\n".join([*kept, ZSHENV_MARKER, wanted]) + "\n", encoding="utf-8")
    return True


def write_with_backup(settings: dict) -> None:
    backup = SETTINGS.with_name(f"{SETTINGS.name}.bak-{datetime.now():%Y%m%d-%H%M%S}")
    backup.touch(mode=0o600)
    backup.write_bytes(SETTINGS.read_bytes())
    SETTINGS.write_text(json.dumps(settings, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> int:
    settings = json.loads(SETTINGS.read_text(encoding="utf-8"))
    changed = False

    model = settings.setdefault("model", {})
    if model.get("model_dir") != MODEL_DIR or model.get("model_dirs") != [MODEL_DIR]:
        model["model_dir"], model["model_dirs"] = MODEL_DIR, [MODEL_DIR]
        changed = True

    auth = settings.setdefault("auth", {})
    if not auth.get("api_key"):
        auth["api_key"] = "omlx-" + secrets.token_urlsafe(24)
        NEW_KEY_MARKER.touch()
        changed = True

    cache = settings.setdefault("cache", {})
    if cache.get("ssd_cache_max_size") != SSD_CACHE_MAX_SIZE:
        cache["ssd_cache_max_size"] = SSD_CACHE_MAX_SIZE
        changed = True

    if changed:
        write_with_backup(settings)
    changed |= restrict_to_owner(SETTINGS)
    changed |= ensure_zshenv_key(auth["api_key"])
    changed |= restrict_to_owner(ZSHENV)
    print("geaendert" if changed else "unveraendert")
    return 0


if __name__ == "__main__":
    sys.exit(main())
