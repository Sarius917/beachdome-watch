# Beachdome-Watcher

Prüft alle 10 Minuten (ca. 7–22 Uhr) den Belegungsplan des Beachdome München
und schickt eine Push-Nachricht aufs Handy, sobald ein Court **neu** frei wird.

- Tage: Do, Fr, Sa, So, Mo – jeweils die nächsten 3 Wochen
- Slots: 13–15, 15–17, 17–19, 19–21 Uhr
- Courts: alle drei
- Nichts wird gebucht, kein Login.

## Einrichtung (einmalig)

1. **ntfy-App** aufs Handy (App Store / Play Store, „ntfy“). Auf „+“ tippen und einen
   Kanalnamen abonnieren, den nur du kennst, z. B. `beachdome-markus-7k3p9x`.
   (Jeder, der den Namen kennt, könnte mitlesen – also etwas Zufälliges anhängen.)
2. Auf GitHub ein **neues öffentliches Repository** anlegen, z. B. `beachdome-watch`.
3. Die Dateien hochladen (`check.py`, `requirements.txt`, `README.md` und
   `.github/workflows/check.yml` – der Ordnerpfad muss genau so stimmen).
4. Im Repo: **Settings → Secrets and variables → Actions → New repository secret**
   - Name: `NTFY_TOPIC`
   - Wert: dein Kanalname aus Schritt 1
5. **Actions**-Tab öffnen → „Beachdome prüfen“ → **Run workflow**.
   Beim ersten Lauf bekommst du alle aktuell freien Slots gemeldet (Test, ob alles geht),
   danach nur noch neu frei gewordene.

## Pausieren / wieder einschalten

Actions-Tab → links „Beachdome prüfen“ → oben rechts „…“ → **Disable workflow**.
Zum Wiederaktivieren an derselben Stelle **Enable workflow**. Geht auch im Handy-Browser.

Hinweis: GitHub schaltet zeitgesteuerte Abläufe automatisch ab, wenn ein öffentliches
Repo 60 Tage lang keine Änderung hatte. Dann einfach wie oben wieder aktivieren.

## Anpassen

Oben in `check.py` im Block KONFIGURATION: Tage im Voraus, Wochentage, Slots.
Prüfzeiten/Frequenz: `cron`-Zeile in `.github/workflows/check.yml` (Zeiten in UTC).
