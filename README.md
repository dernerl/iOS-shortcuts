# iOS Shortcuts

Generatorskripte für signierte Apple-Shortcuts (`.shortcut`-Dateien), gebaut mit Python (`plistlib`) + der `shortcuts` CLI.

## GitHub Issue erstellen

`generate_shortcut.py` baut einen Share-Sheet-Shortcut für Safari: geteilte Seite (Titel + URL) + optionaler Kommentar wird per GitHub REST API als Issue in einem frei konfigurierbaren Repo angelegt.

- Repo (`owner/repo`) und GitHub Personal Access Token sind editierbare Textfelder im Shortcut selbst, nicht hartcodiert
- Läuft komplett automatisch, kein Bestätigungsdialog

### Verwenden

```bash
python3 generate_shortcut.py
open "output/GitHub Issue erstellen.shortcut"
```

Nach dem Import in der Shortcuts-App:
1. GitHub PAT und Ziel-Repo in den entsprechenden Textfeldern eintragen
2. Unter "Details" → "Im Share-Sheet anzeigen" aktivieren
3. In Safari: Teilen → "GitHub Issue erstellen"
