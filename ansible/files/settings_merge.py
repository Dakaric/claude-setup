#!/usr/bin/env python3
"""Ergänzt ~/.claude/settings.json um Hook, Plugins und Marketplaces.

Vorhandenes bleibt. Nur die Werte unter "fixed" werden immer gesetzt.

Aufruf: settings_merge.py <settings.json> <ergaenzung.json>
Ausgabe: "geaendert" oder "unveraendert" (für changed_when im Playbook).
"""

import json
import sys
from pathlib import Path


def add_missing(target: dict, additions: dict) -> bool:
    changed = False
    for key, value in additions.items():
        if key not in target:
            target[key] = value
            changed = True
    return changed


def set_fixed(target: dict, fixed: dict) -> bool:
    changed = False
    for key, value in fixed.items():
        if isinstance(value, dict) and isinstance(target.get(key), dict):
            changed |= set_fixed(target[key], value)
        elif key not in target or target[key] != value:
            target[key] = value
            changed = True
    return changed


def add_hook(settings: dict, event: str, matcher: str, command: str) -> bool:
    entries = settings.setdefault("hooks", {}).setdefault(event, [])
    already_present = any(
        hook.get("command") == command for entry in entries for hook in entry.get("hooks", [])
    )
    if already_present:
        return False
    entries.append({"matcher": matcher, "hooks": [{"type": "command", "command": command}]})
    return True


def main() -> int:
    settings_path, additions_path = Path(sys.argv[1]), Path(sys.argv[2])
    settings = json.loads(settings_path.read_text(encoding="utf-8")) if settings_path.exists() else {}
    additions = json.loads(additions_path.read_text(encoding="utf-8"))

    changed = add_missing(settings.setdefault("enabledPlugins", {}), additions["enabledPlugins"])
    changed |= add_missing(settings.setdefault("extraKnownMarketplaces", {}), additions["extraKnownMarketplaces"])
    for hook in additions["hooks"]:
        changed |= add_hook(settings, hook["event"], hook["matcher"], hook["command"])

    changed |= set_fixed(settings, additions["fixed"])

    if changed:
        settings_path.write_text(json.dumps(settings, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("geaendert" if changed else "unveraendert")
    return 0


if __name__ == "__main__":
    sys.exit(main())
