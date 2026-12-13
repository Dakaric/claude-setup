# Ansible: lokale KI und Orca

`site.yml` richtet einen zweiten Mac so ein, wie der Autor arbeitet: oMLX mit Metal-Kernels, Orca mit CLI und Skills, SkillSpector, Install- und rm-Wächter, Plugins und Skills, dazu ein Block in der `CLAUDE.md`. Das Playbook läuft vom Mac des Autors, dem Steuerrechner, per SSH und lässt sich beliebig oft wiederholen.

Der SSD-Cache von oMLX ist auf 200 GB begrenzt und wird täglich um 04:00 sowie bei jeder Anmeldung über die Admin-API geleert, sofern dann keine Anfrage läuft, (Log: `~/Library/Logs/omlx-cache-leeren.log`); nur diesen Teil spielt `--tags omlx-cache` ein, und läuft dabei gerade eine Anfrage, bricht der Lauf vor dem Neustart ab und holt ihn beim nächsten Mal nach. Der API-Key geht an den lokalen Port von oMLX, das setzt einen Mac mit nur einem Benutzer voraus.

In `~/.omlx/model_settings.json` setzt das Playbook die Einträge der Modelle aus `omlx_modelle` und die Schlüssel auf oberster Ebene, die auch die Datei des Steuerrechners hat. Alles andere auf dem Ziel-Mac bleibt, und vor jeder Änderung entsteht eine Sicherung daneben. Ein Lauf mit `--check` überspringt diesen Schritt.

## Voraussetzungen

- Auf dem Ziel-Mac: entfernte Anmeldung an, Homebrew, Xcode (für die oMLX-Kernels), `claude` im Terminal angemeldet.
- Ein eigener SSH-Schlüssel.
- `inventory.example.ini` nach `inventory.ini` kopiert und ausgefüllt.
- Jede Quelle, die als Skill, Plugin oder MCP-Server installiert wird, hat der Install-Wächter auf dem Steuerrechner geprüft. Die Schritte mit dem Tag `gescannt` laufen erst danach.

## Lokale Dateien

`inventory.ini` enthält Rechnername, Benutzer, Schlüsselpfad, Vorname und den Namen des Autors. Sie bleibt außerhalb des Repos, `.gitignore` hält sie fern.

## Aufruf

```bash
uvx --from ansible-core ansible-playbook -i ansible/inventory.ini ansible/site.yml
```

Das Homebrew-`ansible` auf dem Steuerrechner ist defekt (jinja2 fehlt), deshalb `uvx`.

## Was nicht im Playbook steckt

- Die Modelle für oMLX. Sie kommen per rsync vom Steuerrechner oder von Hugging Face in `~/.omlx/models/`. Über WLAN dauert das lange, ein Thunderbolt- oder USB4-Kabel zwischen den Macs ist deutlich schneller.
- Alles, was `sudo` braucht, etwa der Systemteil des rm-Wächters.

Das Playbook kopiert Skills und Wächter vom Steuerrechner. Es setzt also voraus, dass es dort läuft.
