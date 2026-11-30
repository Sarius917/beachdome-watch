"""
Beachdome-Watcher
Prüft den öffentlichen eBuSy-Belegungsplan des Beachdome München und
schickt eine Push-Nachricht (ntfy), wenn ein Slot NEU frei wird.

Einstellungen: siehe Block KONFIGURATION unten.
"""

import json
import os
import sys
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from playwright.sync_api import sync_playwright

# ---------------- KONFIGURATION ----------------
BASE_URL = "https://beachdome-muenchen.ebusy.de/court-module/2155"
DAYS_AHEAD = 21                      # wie viele Tage im Voraus prüfen
# Welche Slots pro Wochentag geprüft werden (Startzeiten der 2h-Slots).
# 0=Mo, 1=Di, 2=Mi, 3=Do, 4=Fr, 5=Sa, 6=So – nicht aufgeführte Tage werden übersprungen.
ALL_DAY = ["07:00", "09:00", "11:00", "13:00", "15:00", "17:00", "19:00", "21:00"]
SLOTS_BY_WEEKDAY = {
    0: ["15:00", "17:00", "19:00"],             # Montag ab 15 Uhr
    3: ["17:00", "19:00"],                      # Donnerstag ab 17 Uhr
    4: ["13:00", "15:00", "17:00", "19:00"],    # Freitag 13–21 Uhr
    5: ALL_DAY,                                 # Samstag ganzer Tag
    6: ALL_DAY,                                 # Sonntag ganzer Tag
}
COURTS = ["Court 1 (Tribüne)", "Court 2 (Mitte)", "Court 3 (Hinten)"]
# ------------------------------------------------

TZ = ZoneInfo("Europe/Berlin")
STATE_FILE = Path(__file__).parent / "state.json"
NTFY_TOPIC = os.environ.get("NTFY_TOPIC", "").strip()
WOCHENTAG = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]

# Liest die Tabelle inkl. rowspan/colspan in ein Raster ein.
# Ergebnis: {"13:00": ["Buchen", "Saison Abo 26/27", ...], ...}
GRID_JS = """
() => {
  const table = document.querySelector('table');
  if (!table) return null;
  const rows = Array.from(table.querySelectorAll('tbody tr'));
  const grid = [];
  rows.forEach((tr, r) => {
    grid[r] = grid[r] || [];
    let c = 0;
    for (const cell of Array.from(tr.children)) {
      while (grid[r][c] !== undefined) c++;
      const text = (cell.innerText || '').replace(/\\s+/g, ' ').trim();
      const rs = parseInt(cell.getAttribute('rowspan') || '1', 10);
      const cs = parseInt(cell.getAttribute('colspan') || '1', 10);
      for (let i = 0; i < rs; i++) {
        grid[r + i] = grid[r + i] || [];
        for (let j = 0; j < cs; j++) {
          grid[r + i][c + j] = (i === 0) ? text : '(belegt, Fortsetzung)';
        }
      }
      c += cs;
    }
  });
  const out = {};
  for (const row of grid) {
    if (!row || !row.length) continue;
    const m = (row[0] || '').match(/(\\d{2}:\\d{2})/);
    if (!m) continue;
    out[m[1]] = row.slice(1, 1 + 3);
  }
  return out;
}
"""


def is_free(text: str) -> bool:
    return text.strip().lower() == "buchen"


def notify(title: str, message: str, click: str | None = None, priority: str = "high"):
    if not NTFY_TOPIC:
        print("WARNUNG: NTFY_TOPIC nicht gesetzt – keine Push-Nachricht.")
        return
    headers = {"Title": title.encode("utf-8"), "Priority": priority, "Tags": "volleyball"}
    if click:
        headers["Click"] = click
    req = urllib.request.Request(
        f"https://ntfy.sh/{NTFY_TOPIC}", data=message.encode("utf-8"), headers=headers
    )
    urllib.request.urlopen(req, timeout=20)


def load_state() -> dict:
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text())
    return {"free": [], "last_error_day": None, "initialized": False}


def save_state(state: dict):
    STATE_FILE.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n")


def day_url(d: date) -> str:
    return f"{BASE_URL}?selectedDate={d.strftime('%m/%d/%Y')}"


def read_day(page, d: date) -> dict:
    """Liefert {startzeit: [text court1, court2, court3]} für einen Tag."""
    for attempt in range(2):
        page.goto(day_url(d), wait_until="networkidle", timeout=45000)
        # Buchungen werden per JavaScript nachgeladen. Bis dahin steht überall "Buchen".
        # Warten, bis mindestens eine Zelle etwas anderes zeigt (max. 15 s).
        try:
            page.wait_for_function(
                """() => Array.from(document.querySelectorAll('table tbody td, table tbody th'))
                         .map(c => (c.innerText || '').replace(/\\s+/g, ' ').trim())
                         .some(t => t && t.toLowerCase() !== 'buchen'
                                      && !/^\\d{2}:\\d{2}( bis \\d{2}:\\d{2})?$/.test(t))""",
                timeout=15000,
            )
        except Exception:
            pass
        page.wait_for_timeout(1500)
        grid = page.evaluate(GRID_JS)
        if not grid:
            raise RuntimeError(f"Keine Tabelle gefunden für {d} – Seitenlayout geändert?")
        all_cells = [t for row in grid.values() for t in row]
        if all_cells and all(is_free(t) for t in all_cells) and attempt == 0:
            continue  # sieht nach "noch nicht geladen" aus -> einmal neu laden
        return grid
    return grid


def main():
    if not NTFY_TOPIC:
        print("NTFY_TOPIC noch nicht eingetragen – Prüfung übersprungen.")
        return
    now = datetime.now(TZ)
    today = now.date()
    state = load_state()
    previous = set(state.get("free", []))

    target_days = [
        today + timedelta(days=i)
        for i in range(DAYS_AHEAD + 1)
        if (today + timedelta(days=i)).weekday() in SLOTS_BY_WEEKDAY
    ]

    current_free = {}  # key -> info
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(locale="de-DE", timezone_id="Europe/Berlin")
        for d in target_days:
            grid = read_day(page, d)
            for slot in SLOTS_BY_WEEKDAY[d.weekday()]:
                row = grid.get(slot)
                if row is None:
                    continue
                start = datetime.combine(d, datetime.strptime(slot, "%H:%M").time(), TZ)
                if start <= now:
                    continue  # schon begonnen/vorbei
                for idx, text in enumerate(row):
                    if is_free(text):
                        key = f"{d.isoformat()} {slot} C{idx + 1}"
                        current_free[key] = (d, slot, COURTS[idx])
        browser.close()

    new_keys = sorted(set(current_free) - previous)
    print(f"{now:%Y-%m-%d %H:%M} | Tage geprüft: {len(target_days)} | "
          f"frei: {len(current_free)} | neu frei: {len(new_keys)}")

    # Beim allerersten Lauf alles Freie melden, danach nur Neues.
    if new_keys:
        lines = []
        for k in new_keys:
            d, slot, court = current_free[k]
            end = (datetime.strptime(slot, "%H:%M") + timedelta(hours=2)).strftime("%H:%M")
            lines.append(f"{WOCHENTAG[d.weekday()]} {d:%d.%m.} {slot}–{end} · {court}")
        first_day = current_free[new_keys[0]][0]
        title = "Beachdome: Court frei!" if len(new_keys) == 1 else f"Beachdome: {len(new_keys)} Courts frei!"
        notify(title, "\n".join(lines), click=day_url(first_day))

    state["free"] = sorted(current_free)
    state["initialized"] = True
    save_state(state)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"FEHLER: {e}", file=sys.stderr)
        # Höchstens eine Fehler-Nachricht pro Tag
        state = load_state()
        today = datetime.now(TZ).date().isoformat()
        if state.get("last_error_day") != today:
            try:
                notify("Beachdome-Watcher: Fehler",
                       f"Prüfung fehlgeschlagen: {e}\nEvtl. hat sich die Seite geändert.",
                       priority="default")
            except Exception:
                pass
            state["last_error_day"] = today
            save_state(state)
        sys.exit(1)
