## Lokale KI, Orca und Sicherheit

- Auf diesem Mac läuft eine lokale KI über oMLX (`http://127.0.0.1:8000`, Schlüssel in der Umgebungsvariable `OMLX_API_KEY`). Installiert ist das Modell `gemma-4-26b-a4b`, `qwen3.6-35b-a3b` kommt nach. Einfache Arbeit wie Lesen, Suchen und Zusammenfassen kann dorthin gehen: Das kostet nichts, und die Daten bleiben auf dem Mac.
- Orca verwaltet mehrere Claude-Sitzungen, jede in einer eigenen Arbeitskopie (Skills `orca-cli` und `orchestration`). Nur nutzen, wenn {{ besitzer }} das möchte.
- Neue Skills, Plugins oder MCP-Server erst installieren, wenn der Install-Wächter sie als SAFE einstuft: `python3 ~/.claude/tools/install-waechter/waechter.py pruefen <quelle> --ziel <name>`. Bei jedem anderen Ergebnis entscheidet {{ besitzer }} selbst, per Touch ID mit `waechter.py freigeben <bericht-id>`.
- Verweigert der rm-Wächter ein Löschen, anhalten und {{ besitzer }} fragen. Nie über `/bin/rm` oder einen anderen Weg umgehen.
- Beim Schreiben von Code den Skill `clean-code-readability` laden, bei neuen Funktionen und Fehlern zusätzlich `tdd`. Ist ein Bereich unbekannt, erst mit `zoom-out` den Überblick holen.
- Oberflächen mit dem Skill `impeccable` bauen und prüfen. Den Hauptweg einer neuen Funktion mit Playwright im Browser durchklicken.
- Vor dem Pull Request läuft der Skill `ponytail:ponytail-review` über die Änderung. Geht es um Logins, Zugangsdaten oder Eingaben von außen, zusätzlich der Skill `security-audit`.
