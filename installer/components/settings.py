from ..config import fixed_settings, includes, merge_file, settings_path, template
from ..model import Context, Platform, Result, Support

KEY = "einstellungen"
TITLE = "Claude-Code-Einstellungen"
DESCRIPTION = "Rechte, Bypass-Modus und einstündigen Prompt-Cache einrichten"
DEFAULT = True


def supported(platform: Platform) -> Support:
    return Support("ja")


def is_done(ctx: Context) -> bool:
    return includes(settings_path(ctx), template("settings.json"), fixed_settings())


def plan(ctx: Context) -> list[str]:
    mode = fixed_settings()["permissions"]["defaultMode"]
    return [f"{settings_path(ctx)} sichern und zusammenführen; Modus {mode} fest setzen, andere vorhandene Werte behalten."]


def apply(ctx: Context) -> Result:
    merge_file(settings_path(ctx), template("settings.json"), fixed_settings())
    return Result(KEY, "erledigt")
