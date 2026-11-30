# Beachdome-Watcher

Prüft alle 10 Minuten (ca. 7–22 Uhr) den Belegungsplan des Beachdome München
und schickt eine Push-Nachricht aufs Handy, sobald ein Court **neu** frei wird.

- Tage: Do, Fr, Sa, So, Mo – jeweils die nächsten 3 Wochen
- Slots: 13–15, 15–17, 17–19, 19–21 Uhr
- Courts: alle drei
- Nichts wird gebucht, kein Login.


## Pausieren / wieder einschalten

Actions-Tab → links „Beachdome prüfen“ → oben rechts „…“ → **Disable workflow**.
Zum Wiederaktivieren an derselben Stelle **Enable workflow**. Geht auch im Handy-Browser.

Hinweis: GitHub schaltet zeitgesteuerte Abläufe automatisch ab, wenn ein öffentliches
Repo 60 Tage lang keine Änderung hatte. Dann einfach wie oben wieder aktivieren.

## Anpassen

Oben in `check.py` im Block KONFIGURATION: Tage im Voraus, Wochentage, Slots.
Prüfzeiten/Frequenz: `cron`-Zeile in `.github/workflows/check.yml` (Zeiten in UTC).
