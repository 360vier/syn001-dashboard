# Kundensicht SYN001

Projektübersicht für synava/medavis zum gemeinsamen Blick im Jour fixe: in welcher Phase wir sind, was im nächsten Jour fixe ansteht, was zu entscheiden ist, wer was zu tun hat, wo die Arbeitsstände liegen und was passiert ist.

- Öffentlich: https://360vier.github.io/syn001-dashboard/ (GitHub Pages aus diesem Repo, `main`, Datei `index.html`)
- Mitentwickeln: 360VIER-Team

## Dateien

| Datei | Inhalt | Wer pflegt |
|---|---|---|
| `kunden-stand.json` | Projekt-Kopf, Phasen mit Meilensteinen, Weg zur Übergabe, Agenda und Schwerpunkte für den Jour fixe, Themen mit Stand und nächsten Schritten, Lieferungen, Links zur Informationsarchitektur, Ereignisse, Termine, Links, Texte zu Entscheidungen | von Hand |
| `regeln.json` | ClickUp-Listen, Angebotsinhalte (Abschnitt „Angebot“), Prüfsummen für die Namensprüfung | selten |
| `vorlage/` | Gestaltung: `stil.css`, `seite.js` (Detailkarten, Filter, Sprungleiste), Logo | Entwicklung |
| `erzeugen.py` | liest ClickUp, die beiden JSON-Dateien und `vorlage/`, schreibt `index.html` (öffentlich) und `kundensicht.html` (dieselbe Seite ohne Dokumentgerüst, nicht im Repo) | Entwicklung |
| `index.html` | erzeugt, nicht von Hand ändern | – |

Live aus ClickUp kommen: „bei euch“ aus der Liste „Eure Aufgaben“ (synava), „bei uns“ aus den Unteraufgaben der Epics mit Status doing/blocked/acceptance; „acceptance client“ erscheint als „bei euch: Abnehmen …“. Prüfschleife: Hat jemand von synava eine Aufgabe aus „Eure Aufgaben“ am oder nach dem Fälligkeitstag kommentiert (ohne Fälligkeit: überhaupt), steht sie unter „bei uns“ mit dem Tag der Rückmeldung. Was die Rückmeldung für Timeline und Agenda bedeutet, tragen wir in `kunden-stand.json` nach. Offene Fragen, Entscheidungen zur Freigabe und bestätigte Entscheidungen kommen aus dem Decision Log; Einträge mit Ebene „intern“ oder Status „abgelöst“ erscheinen nicht. Titel und Hinweise lassen sich in `kunden-stand.json` unter `entscheidungen` je DL-Nummer überschreiben.

Häufige Pflege in `kunden-stand.json`:

- `agenda`: feste Agenda für genau einen Jour fixe (`datum`, `titel`, `sub`, `link`, `punkte`). Ist sie für den nächsten Termin gesetzt, ersetzt sie Phasenpunkte, offene Fragen und Aufgaben in der Agenda.
- `schwerpunkte`: je Datum ein Schwerpunkt, der die erzeugte Agenda ergänzt.
- `informationsarchitektur.artefakte`: Links zu Sitemap, ConceptCards und weiteren Arbeitsständen; Reihenfolge der Liste ist die Reihenfolge auf der Seite.
- `phasen`, `weg_uebergabe`, `termine`: Zeitplan oben, Weg zur Übergabe, Termine in der Seitenleiste des Jour fixe.

## Ablauf

```bash
export CLICKUP_TOKEN=pk_…   # eigener persönlicher Token: ClickUp > Einstellungen > Apps
python3 erzeugen.py         # nur Python-Standardbibliothek
git add -A && git commit -m "…" && git push
```

Nach dem Push ist die Seite nach etwa einer Minute live. Vorher `git pull`, damit keine Änderung des anderen verloren geht.

Ohne Veröffentlichung ansehen: `python3 erzeugen.py --vorschau` schreibt `vorschau.html` und `vorschau-artefakt.html` (nicht im Repo), `index.html` bleibt unverändert. Mit `--heute=2026-12-15` lässt sich die Seite für ein anderes Datum prüfen (Phase, Agenda, Weg).

## Regeln für die Seite

- Kundensprache, per du. Gestaltung: dunkler Einstieg, danach hell, Schrift Jost. Auf Laptop und Handy prüfen.
- Keine Stunden, Preise, Prozent, Personentage. Keine Vornamen von Personen (synava wie 360VIER); einzige Ausnahme ist die Ansprechperson im Fuß der Seite. `erzeugen.py` bricht ab, wenn so etwas auf der Seite landet; die Namen stehen nur als Prüfsumme in `regeln.json`. Neue Person ergänzen: `python3 -c "import hashlib;print(hashlib.sha256('vorname'.lower().encode()).hexdigest())"` und unter `schutz_hashes` eintragen.
- Keine internen Inhalte (Notetaker-Transkripte, interne Docs, Zugangsdaten, Links mit Zugangsschlüssel). Das Repo ist öffentlich.
- Aussagen nur aus Terminen, Mails, Tickets oder Protokollen; Mails als Betreff nennen, nicht verlinken.
- Nichts an synava schicken: Kevin versendet.
