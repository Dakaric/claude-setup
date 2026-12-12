#!/usr/bin/env python3
"""Setzt in ~/.omlx/settings.json den Modellordner und einen API-Key und trägt den Key in ~/.zshenv ein.

Ein vorhandener Key bleibt. Der Key erscheint nie in der Ausgabe.
Ausgabe: "geaendert" oder "unveraendert".
"""

import json
import secrets
import shlex
import stat
import sys
from pathlib import Path

HOME = Path.home()
SETTINGS = HOME / ".omlx" / "settings.json"
ZSHENV = HOME / ".zshenv"
MODEL_DIR = str(HOME / ".omlx" / "models")
ZSHENV_MARKER = "# oMLX-Schlüssel, eingetragen von claude-setup"


def restrict_to_owner(path: Path) -> bool:
    if stat.S_IMODE(path.stat().st_mode) == 0o600:
        return False
    path.chmod(0o600)
    return True


def ensure_zshenv_key(api_key: str) -> bool:
    lines = ZSHENV.read_text(encoding="utf-8").splitlines() if ZSHENV.exists() else []
    wanted = f"export OMLX_API_KEY={shlex.quote(api_key)}"
    if wanted in lines:
        return False
    kept = [line for line in lines if not line.startswith("export OMLX_API_KEY=") and line != ZSHENV_MARKER]
    # Erst sperren, dann schreiben: der Key liegt nie in einer offenen Datei.
    ZSHENV.touch(mode=0o600)
    restrict_to_owner(ZSHENV)
    ZSHENV.write_text("\n".join([*kept, ZSHENV_MARKER, wanted]) + "\n", encoding="utf-8")
    return True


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
        changed = True

    changed |= restrict_to_owner(SETTINGS)
    if changed:
        SETTINGS.write_text(json.dumps(settings, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    changed |= ensure_zshenv_key(auth["api_key"])
    changed |= restrict_to_owner(ZSHENV)
    print("geaendert" if changed else "unveraendert")
    return 0


if __name__ == "__main__":
    sys.exit(main())
