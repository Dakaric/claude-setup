#!/usr/bin/env python3
"""Überträgt die Sampling-Einstellungen der verwalteten Modelle in ~/.omlx/model_settings.json.

Für die verwalteten Modelle und für Schlüssel auf oberster Ebene, die auch die Quelle hat, gilt die
Quelle. Einträge anderer Modelle und zusätzliche Schlüssel der Zieldatei bleiben.
Vor jeder Änderung entsteht eine Sicherung neben der Datei.

Aufruf: model_settings_merge.py <model_settings.json> <Quelle als Base64> <Modell>...
Ausgabe: "geaendert" oder "unveraendert" (für changed_when im Playbook).
"""

import base64
import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path


def merge(current: dict, source: dict, managed: list) -> dict:
    models = {name: entry for name, entry in (current.get("models") or {}).items() if name not in managed}
    models.update({name: entry for name, entry in source["models"].items() if name in managed})
    return {**current, **source, "models": models}


def read_target(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        sys.exit(f"{path} ist kein gültiges JSON ({error}). Bitte reparieren oder entfernen.")


def back_up(path: Path) -> None:
    backup = path.with_name(f"{path.name}.bak-{datetime.now():%Y%m%d-%H%M%S}")
    shutil.copy2(path, backup)


def write_atomically(path: Path, settings: dict) -> None:
    draft = path.with_name(path.name + ".neu")
    draft.write_text(json.dumps(settings, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if path.exists():
        shutil.copymode(path, draft)
    os.replace(draft, path)


def main() -> int:
    target, payload, managed = Path(sys.argv[1]), sys.argv[2], sys.argv[3:]
    source = json.loads(base64.b64decode(payload))
    exists = target.exists()
    current = read_target(target) if exists else {}
    merged = merge(current, source, managed)

    if exists and merged == current:
        print("unveraendert")
        return 0

    if exists:
        back_up(target)
    write_atomically(target, merged)
    print("geaendert")
    return 0


if __name__ == "__main__":
    sys.exit(main())
