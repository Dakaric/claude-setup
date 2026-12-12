#!/usr/bin/env python3
"""Spricht mit der Admin-API des lokalen oMLX.

clear   leert den SSD-Cache. Nur oMLX selbst darf das, ein Löschen der Dateien von außen verwaist seinen Index.
restart startet oMLX neu, aber nur, wenn keine Anfrage läuft.

Der API-Key kommt zur Laufzeit aus ~/.omlx/settings.json und erscheint nie in der Ausgabe.
Läuft mit dem Python von macOS (3.9).
"""

import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

SETTINGS = Path.home() / ".omlx" / "settings.json"
BREW = "/opt/homebrew/bin/brew"
CLEAR_TIMEOUT_SECONDS = 600
QUERY_TIMEOUT_SECONDS = 30
HEALTH_ATTEMPTS = 60
# Ohne Proxy: der Key darf den Mac nicht verlassen.
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def read_settings() -> dict:
    return json.loads(SETTINGS.read_text(encoding="utf-8"))


def base_url(settings: dict) -> str:
    return f"http://127.0.0.1:{settings.get('server', {}).get('port', 8000)}"


def call_admin(method: str, route: str, timeout: int) -> dict:
    settings = read_settings()
    api_key = settings.get("auth", {}).get("api_key")
    if not api_key:
        raise RuntimeError(f"Kein auth.api_key in {SETTINGS}")
    request = urllib.request.Request(
        f"{base_url(settings)}/admin/api/{route}",
        method=method,
        headers={"Authorization": f"Bearer {api_key}"},
    )
    with OPENER.open(request, timeout=timeout) as response:
        return json.loads(response.read())


def is_refused(error: urllib.error.URLError) -> bool:
    return isinstance(error.reason, ConnectionRefusedError)


def ensure_idle() -> None:
    try:
        activity = call_admin("GET", "activity", QUERY_TIMEOUT_SECONDS)
    except urllib.error.URLError as error:
        if is_refused(error):
            return
        raise
    models = activity.get("active_models", {})
    counts = [models.get("total_active_requests"), models.get("total_waiting_requests")]
    if counts != [0, 0]:
        raise RuntimeError(f"Es laufen oder warten Anfragen (aktiv, wartend): {counts}")


def wait_until_healthy() -> None:
    url = f"{base_url(read_settings())}/health"
    for _ in range(HEALTH_ATTEMPTS):
        try:
            with OPENER.open(url, timeout=QUERY_TIMEOUT_SECONDS):
                return
        except OSError:
            time.sleep(1)
    raise RuntimeError(f"oMLX antwortet nach {HEALTH_ATTEMPTS} Versuchen nicht auf {url}")


def clear() -> str:
    result = call_admin("POST", "ssd-cache/clear", CLEAR_TIMEOUT_SECONDS)
    return f"Cache geleert: {json.dumps(result, ensure_ascii=False)}"


def restart() -> str:
    ensure_idle()
    subprocess.run([BREW, "services", "restart", "omlx"], check=True)
    wait_until_healthy()
    return "oMLX neu gestartet"


COMMANDS = {
    "clear": (clear, "Cache nicht geleert"),
    "restart": (restart, "oMLX nicht neu gestartet"),
}


def log(message: str) -> None:
    print(f"{datetime.now().isoformat(timespec='seconds')} {message}", flush=True)


def main(arguments: list) -> int:
    command, failure = COMMANDS[arguments[0]]
    try:
        log(command())
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as error:
        log(f"{failure}: {error}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
