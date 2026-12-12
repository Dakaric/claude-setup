import json
from pathlib import Path

from .fsutil import backup, merge_json, override_json, read_json, write_json
from .model import Context

ROOT = Path(__file__).resolve().parents[1]


def template(name: str):
    return read_json(ROOT / "templates" / name, {})


def settings_path(ctx: Context) -> Path:
    return ctx.home / ".claude/settings.json"


def fixed_settings() -> dict:
    return json.loads((ROOT / "installer" / "fixed_settings.json").read_text(encoding="utf-8"))


def merged_json(current: dict, extra: dict, fixed: dict | None) -> dict:
    return override_json(merge_json(current, extra), fixed or {})


def includes(path: Path, extra: dict, fixed: dict | None = None) -> bool:
    if not path.exists():
        return False
    current = read_json(path, {})
    return merged_json(current, extra, fixed) == current


def merge_file(path: Path, extra: dict, fixed: dict | None = None) -> None:
    current = read_json(path, {})
    merged = merged_json(current, extra, fixed)
    if not path.exists() or current != merged:
        backup(path)
        write_json(path, merged)
