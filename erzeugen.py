#!/usr/bin/env python3
"""Kundensicht SYN001: Projektstand für den Jour fixe, aus ClickUp und kunden-stand.json.

Ausgabe: index.html (öffentliche Seite) und kundensicht.html (Artefakt-Fassung ohne Dokumentgerüst).
  python3 erzeugen.py --vorschau          schreibt nur vorschau.html und vorschau-artefakt.html (privat, stehen in .gitignore)
  python3 erzeugen.py --heute=2026-12-03  rechnet mit einem anderen Tag (zum Prüfen)
Gestaltung: vorlage/stil.css, Verhalten: vorlage/seite.js, Logo: vorlage/logo-360vier-weiss.png.
Status in Kundensprache, keine Stunden, keine Beschreibungen aus ClickUp, keine Teamnamen. Regeln: regeln.json."""
import json, subprocess, urllib.request, datetime as dt, html, pathlib, re, sys, base64, hashlib

HERE = pathlib.Path(__file__).parent
VOR = HERE / "vorlage"
R = json.load(open(HERE / "regeln.json"))
KS = json.loads((HERE / "kunden-stand.json").read_text())
API = "https://api.clickup.com/api/v2"
E = html.escape
VORSCHAU = "--vorschau" in sys.argv
_h = [a.split("=", 1)[1] for a in sys.argv if a.startswith("--heute=")]
heute = dt.date.fromisoformat(_h[0]) if _h else dt.date.today()
jetzt_std = 0 if _h else dt.datetime.now().hour
stand = heute.strftime("%d.%m.%Y")


def token():
    import os
    if os.environ.get("CLICKUP_TOKEN"): return os.environ["CLICKUP_TOKEN"].strip()
    try:
        return subprocess.run(["security", "find-generic-password", "-s", "greenhouse-meister-clickup", "-w"],
                              capture_output=True, text=True, check=True).stdout.strip()
    except Exception:
        raise SystemExit("Kein ClickUp-Schlüssel: CLICKUP_TOKEN setzen (persönlicher API-Token aus ClickUp, Einstellungen > Apps).")
def get(path, tok):
    req = urllib.request.Request(API + path, headers={"Authorization": tok})
    return json.load(urllib.request.urlopen(req, timeout=60))
def tasks(list_id, tok):
    out, page = [], 0
    while True:
        d_ = get(f"/list/{list_id}/task?include_closed=true&subtasks=true&page={page}", tok)
        out += d_.get("tasks", [])
        if d_.get("last_page", True) or not d_.get("tasks"): break
        page += 1
    return out
def kstatus(st, nr):
    if str(nr) in R["wartet_auf_kunde"] and st not in ("acceptance client", "done"): return "wartet auf euch"
    for k, vs in R["status_text"].items():
        if st in vs: return k
    return "in Arbeit"
def cf(t, name):
    for c in t.get("custom_fields", []):
        if c["name"] != name: continue
        v = c.get("value")
        if c["type"] == "drop_down" and v is not None:
            for i, o in enumerate(c["type_config"].get("options", [])):
                if o.get("orderindex", i) == v: return o["name"]
            return None
        return v
def d(s):
    """ISO-Datum, oder deutsch „10.12.“ / „10.12.2026“; ohne Jahr das nächstliegende zu heute."""
    m = re.fullmatch(r"(\d{1,2})\.(\d{1,2})\.(\d{4})?", s.strip())
    if not m: return dt.date.fromisoformat(s)
    if m[3]: return dt.date(int(m[3]), int(m[2]), int(m[1]))
    return min((dt.date(heute.year + j, int(m[2]), int(m[1])) for j in (-1, 0, 1)), key=lambda x: abs((x - heute).days))
def ms_tag(ms): return dt.datetime.fromtimestamp(int(ms) / 1000).date() if ms else None
WT = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
WTL = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
def tag(x): return x.strftime("%d.%m.")
def wtag(x): return f"{WT[x.weekday()]} {tag(x)}"
def spanne(v, b):
    if v == b: return tag(v)
    return (v.strftime("%d.") if v.month == b.month else tag(v)) + "–" + tag(b)
def url_t(t): return t.get("url") or "https://app.clickup.com/t/" + t["id"]

# ---------- Daten aus ClickUp ----------
tok = token()
epics, ALLE = {}, {}
for lid in R["listen_epics"] + [R.get("liste_pm", "1201260000003429")]:
    for t in tasks(lid, tok):
        ALLE[t["id"]] = t
        if lid in R["listen_epics"] and t.get("custom_item_id") == R["epic_typ_id"] and not t.get("parent"):
            nr = int(t["name"].split("·")[0].strip())
            epics[nr] = {"nr": nr, "name": t["name"].split("·", 1)[1].strip(), "st": t["status"]["status"], "url": url_t(t), "id": t["id"]}
for e in epics.values(): e["k"] = kstatus(e["st"], e["nr"])

def rueckmeldung(tid):
    """Tag des letzten Kommentars von euch (Absender nicht @360vier.de) an einer Aufgabe, sonst None."""
    ks = [ms_tag(c["date"]) for c in get(f"/task/{tid}/comment", tok).get("comments", [])
          if (c.get("user") or {}).get("email") and not c["user"]["email"].lower().endswith("@360vier.de")]
    return max(ks) if ks else None

# Prüfschleife: Hat synava an einer Aufgabe am oder nach dem Fälligkeitstag kommentiert (ohne Fälligkeit: überhaupt),
# liegt der Ball bei uns. Die Aufgabe steht dann unter „bei uns“ mit dem Tag eurer Rückmeldung, nicht mehr als überfällig bei euch.
bei_euch, beantwortet = [], []
for t in tasks(R.get("liste_synava", "1201260000004980"), tok):
    if t.get("parent") or t["status"]["status"] in ("done", "closed") or t["status"].get("type") == "closed": continue
    if "Anreise" in t["name"]: continue
    it = {"wer": "euch", "text": re.sub(r"^[A-ZÄÖÜ]{3,}\s*\|\s*", "", re.sub(r"\s*·.*$", "", t["name"])).strip(), "bis": ms_tag(t.get("due_date")), "url": url_t(t)}
    r = rueckmeldung(t["id"])
    if r and (not it["bis"] or r >= it["bis"]): beantwortet.append(dict(it, wer="uns", bis=None, st=f"eure Rückmeldung vom {tag(r)}", rueck=r))
    else: bei_euch.append(it)

AKTIV = {"doing": "in Arbeit", "blocked": "blockiert", "acceptance internal": "in Prüfung bei uns", "deployment": "in Arbeit", "acceptance client": "zur Abnahme bei euch"}
_epic_nr = {e["id"]: e["nr"] for e in epics.values()}
def _sauber(n):
    n = re.sub(r"^\s*\d+(?:\.\d+)?\s*·\s*", "", n)
    return re.sub(r"^(?:IA|UX|Delivery|PM)\s*•\s*", "", n).strip()
arbeit = {}
for t in ALLE.values():
    nr = _epic_nr.get(t.get("parent"))
    st = t["status"]["status"]
    if nr and st in AKTIV:
        arbeit.setdefault(nr, []).append({"name": _sauber(t["name"]), "st": AKTIV[st], "url": url_t(t), "bei_euch": st == "acceptance client"})

# Entscheidungslog: nur was euch betrifft. Offen = offene Frage, zur Freigabe = eure Freigabe steht aus, bestätigt = freigegeben.
DLX = KS.get("entscheidungen", {})
# Bereiche vorübergehend ausblenden (bleiben im Code): kunden-stand.json → "ausblenden": ["entscheidungen", …]
AUS = set(KS.get("ausblenden", []))
CLUSTER = {"PM": "Zusammenarbeit", "Design": "Design", "Technik": "Technik"}
ent = []
for t in tasks(R["liste_decision_log"], tok):
    st, typ, eb, kf = t["status"]["status"], cf(t, "Typ"), cf(t, "Ebene"), cf(t, "Kundenfreigabe")
    if eb == "intern" or st == "abgelöst": continue
    m = re.match(r"\s*(DL-\d+)\s*·\s*(.+)", t["name"])
    if not m: continue
    did, titel = m.group(1), re.sub(r"^Offen:\s*", "", m.group(2)).strip()
    if typ == "Offene Frage": art = "offen"
    elif st == "bestätigt" or kf == "ja": art = "bestaetigt"
    elif kf == "ausstehend": art = "freigabe"
    else: continue
    o = DLX.get(did, {})
    ent.append({"id": did, "titel": o.get("frage", titel), "hinweis": o.get("hinweis", ""), "wer": "euch" if eb == "Kunde" else "gemeinsam",
                "liegt": o.get("liegt_bei") or ("euch" if eb == "Kunde" else "euch und uns gemeinsam"), "art": art,
                "cluster": CLUSTER.get(cf(t, "Cluster"), "Weitere"), "jf": bool(o.get("jf"))})
ent.sort(key=lambda x: int(x["id"][3:]))
offen = sorted([x for x in ent if x["art"] == "offen"], key=lambda x: (not x["jf"], x["wer"] != "euch", int(x["id"][3:])))
freigabe = [x for x in ent if x["art"] == "freigabe"]
bestaetigt = [x for x in ent if x["art"] == "bestaetigt"]

# ---------- Termine, Phase, Themen ----------
JF = KS["jour_fixe"]; j0 = d(JF["erster"]); _aus = set(JF.get("aussetzen", []))
jf_alle, _k = [], j0
while _k <= heute + dt.timedelta(days=200):
    if _k.isoformat() not in _aus: jf_alle.append(_k)
    _k += dt.timedelta(days=7)
jf_nr = {x: i + 1 for i, x in enumerate(jf_alle)}
def jf_zeit(x): return JF.get("zeiten", {}).get(x.isoformat(), JF["zeit"])  # abweichende Uhrzeit für einzelne Termine
naechster = next(x for x in jf_alle if x > heute or (x == heute and jetzt_std < 12))
_i = jf_alle.index(naechster)
letzter = jf_alle[_i - 1] if _i else None
danach = jf_alle[_i + 1]
seit = letzter or j0
SCHWER = KS.get("schwerpunkte", {})  # je Datum ein Schwerpunkt, ergänzt die erzeugte Agenda
KAG = KS.get("agenda")  # feste Agenda für genau einen Termin (datum, titel, sub, link, punkte); ersetzt dann Phase, Fragen und Aufgaben
if not (KAG and KAG.get("datum") and d(KAG["datum"]) == naechster): KAG = None

PH = KS["phasen"]
for p in PH: p["v"], p["b"] = d(p["von"]), d(p["bis"])
akt = next((p for p in PH if p["v"] <= heute <= p["b"]), next((p for p in PH if p["v"] > heute), PH[-1]))
ms_next = next((p["meilenstein"] for p in PH if p.get("meilenstein") and d(p["meilenstein"]["datum"]) >= heute), None)
WEG = KS.get("weg_uebergabe")
if WEG and d(WEG["bis"]) < heute: WEG = None

TH = KS["themen"]; TNAME = {t["id"]: t["titel"] for t in TH}
EV = sorted(KS["ereignisse"], key=lambda x: x["datum"], reverse=True)
LF = sorted(KS.get("lieferungen", []), key=lambda x: x["datum"], reverse=True)
def _thema_fuer(name):
    for t in TH:
        if any(re.search(r"\b" + re.escape(w) + r"\b", name) for w in t["stichworte"]): return t["id"]
    return TH[0]["id"]
_nr_thema = {n: t["id"] for t in TH for n in t["epics"]}
euch = [dict(x, thema=_thema_fuer(x["text"])) for x in bei_euch]
uns = [dict(x, thema=_thema_fuer(x["text"])) for x in sorted(beantwortet, key=lambda x: x["rueck"], reverse=True)]
for n, xs in arbeit.items():
    for x in xs:
        th = _nr_thema.get(n, TH[0]["id"])
        if x["bei_euch"]: euch.append({"wer": "euch", "text": "Abnehmen: " + x["name"], "bis": None, "url": x["url"], "thema": th})
        else: uns.append({"wer": "uns", "text": x["name"], "st": x["st"], "url": x["url"], "thema": th})
for t in TH:
    for x in t.get("naechstes", []):
        it = {"wer": x["wer"], "text": x["text"], "bis": d(x["bis"]) if x.get("bis") else None, "url": x.get("url"), "thema": t["id"]}
        (uns if x["wer"] == "uns" else euch).append(it)
def _ueber(x): return bool(x.get("bis")) and x["bis"] < heute
euch.sort(key=lambda x: (not _ueber(x), x.get("bis") is None, x.get("bis") or heute, x["wer"] == "gemeinsam"))
n_ueber = sum(_ueber(x) for x in euch)

# ---------- Bausteine ----------
WER = {"euch": "bei euch", "uns": "bei uns", "gemeinsam": "gemeinsam"}
STC = {"offen": "s-offen", "in Arbeit": "s-arbeit", "blockiert": "s-wartet", "in Prüfung bei uns": "s-arbeit", "wartet auf euch": "s-wartet",
       "zur Abnahme bei euch": "s-abnahme", "abgenommen": "s-fertig"}
SRC = {"termin": "Termin", "mail": "Mail", "ticket": "Ticket", "lieferung": "Lieferung"}
def chip(text, cls): return f'<span class="chip {cls}">{E(text)}</span>'
def wer_chip(w): return chip(WER[w], "w-" + w)
def tk(url, txt="Ticket"): return f'<a href="{E(url)}" target="_blank" rel="noopener">{E(txt)}</a>' if url else ""
def faellig(x):
    if not x.get("bis"): return ""
    return f'<span class="ueber">überfällig seit {tag(x["bis"])}</span>' if _ueber(x) else f'<span>bis {tag(x["bis"])}</span>'
def links_ev(x):
    o = ""
    if x.get("link"): o += f' <a href="{E(x["link"])}" target="_blank" rel="noopener">{E(x.get("link_text") or "ansehen")}</a>'
    if x.get("ticket"): o += f' <a href="https://app.clickup.com/t/{E(x["ticket"])}" target="_blank" rel="noopener">Ticket</a>'
    if x.get("mail"): o += f' <span class="mail">· {E(x["mail"])}</span>'
    return o
def kopf(label, titel, intro=""):
    return (f'<p class="label">{E(label)}</p>' if label else "") + f'<h2>{titel}</h2>' + (f'<p class="intro">{intro}</p>' if intro else "")
def gruppe_links(g): return [x for x in KS.get("links", []) if g and x["gruppe"] == g]  # Links einer Gruppe der Linkliste, z. B. für Agenda und Aufgaben
def aufg_links(x):  # Unterlagen zu einer Aufgabe: kunden-stand.json → "aufgaben_links" (Ticket-ID → Linkgruppe)
    xs = gruppe_links(KS.get("aufgaben_links", {}).get((x.get("url") or "").rstrip("/").split("/")[-1]))
    return '<br><span class="muted">Unterlagen: </span>' + " · ".join(tk(l["link"], l["titel"]) for l in xs) if xs else ""
def plural(n, eins, viele): return f"{n} {eins if n == 1 else viele}"

# ---------- Einstieg ----------
_logo = "data:image/png;base64," + base64.b64encode((VOR / "logo-360vier-weiss.png").read_bytes()).decode()
P = KS["projekt"]
kz = []
if ms_next:
    _t = (d(ms_next["datum"]) - heute).days
    kz.append(f'<li><a href="#{"weg" if WEG else "jourfixe"}"><i class="dot d-brand"></i><b>{_t}</b><span>{"Tag" if _t == 1 else "Tage"} {E(ms_next["kurz"])}</span></a></li>')
if "entscheidungen" not in AUS: kz.append(f'<li><a href="#entscheidungen"><i class="dot d-orange"></i><b>{len(offen)}</b><span>offene {"Frage" if len(offen) == 1 else "Fragen"}</span></a></li>')
kz.append(f'<li><a href="#aufgaben"><i class="dot ring d-orange"></i><b>{len(euch)}</b><span>{"Aufgabe" if len(euch) == 1 else "Aufgaben"} bei euch'
          + (f', {n_ueber} überfällig' if n_ueber else "") + '</span></a></li>')
kz.append(f'<li><a href="#jourfixe"><i class="dot ring d-hell"></i><b>{wtag(naechster)}</b><span>{E(jf_zeit(naechster))} · nächster Jour fixe</span></a></li>')
phs = ""
for i, p in enumerate(PH, 1):
    if p["b"] < heute: zst, pp = "fertig", 100
    elif p["v"] <= heute: zst, pp = "jetzt", round(((heute - p["v"]).days + .5) / ((p["b"] - p["v"]).days + 1) * 100, 1)
    else: zst, pp = ("ausblick" if p.get("ausblick") else "kommt"), 0
    phs += (f'<li class="ph {zst}" style="--p:{pp}%"><span class="bar"><i></i></span>' + ('<span class="heute">Heute</span>' if zst == "jetzt" else "")
            + f'<span class="nr">Phase {i}</span><b>{E(p["name"])}' + ('<span class="tagm">jetzt</span>' if zst == "jetzt" else "")
            + f'</b><span class="zeit">{E(p["zeit"])}</span><p>{E(p["ergebnis"])}</p></li>')
hero = (f'<header class="hero"><div class="wrap"><div class="top"><img class="logo" src="{_logo}" alt="360VIER"><span class="stand">Stand {stand}</span></div>'
        f'<h1 class="kicker">{E(P["kicker"])}</h1>'
        f'<div class="plan"><div class="plan-kopf"><h2>Zeitplan</h2><span>{E(P["ziel"])}</span></div><ol class="phs" style="--n:{len(PH)}">{phs}</ol>'
        f'<p class="plan-fuss">{E(P["hinweis"])}</p></div><ul class="kz">{"".join(kz)}</ul></div></header>')

# ---------- Jour fixe: Agenda aus Phase und Stand ----------
ag = []
def ag_li(titel, hint="", punkte=(), ziel=None, ziel_text="", cls="", marke=""):
    pu = ("<ul>" + "".join(f"<li>{x}</li>" for x in punkte) + "</ul>") if punkte else ""
    if ziel == "lieferungen": ziel, ziel_text = "ia", ZIEL["ia"]
    if ziel in AUS: ziel = None
    zu = f'<a class="zu" href="#{ziel}">{E(ziel_text)} →</a>' if ziel else ""
    body = (f"<p>{hint}</p>" if hint else "") + pu + zu
    kopf_ = f'<h3>{E(titel)}{marke}</h3>'
    # Akkordeon: jeder Agendapunkt klappt auf, der erste ist offen
    inner = (f'<details class="agd"{" open" if not ag else ""}><summary>{kopf_}</summary><div class="agb">{body}</div></details>' if body else f'<div>{kopf_}</div>')
    ag.append(f'<li class="{cls}">{inner}</li>')
ZIEL = {"weg": "Zur Timeline", "entscheidungen": "Zu den Entscheidungen", "ia": "Zur Informationsarchitektur", "aufgaben": "Zu den Aufgaben"}
_seit_ev = [x for x in EV if d(x["datum"]) >= seit]
ag_li(f"Seit dem letzten Jour fixe am {tag(letzter)}" if letzter else "Seit dem Start",
      "" if _seit_ev else "Seitdem ist nichts Neues eingetragen.",
      [f'<span class="f">{tag(d(x["datum"]))}</span> {E(x["text"])}' for x in _seit_ev[:4]])
_neu = [x for x in LF if d(x["datum"]) >= seit]
if _neu:
    ag_li("Neue Lieferungen ansehen", "Euer erster Eindruck, und bis wann ihr Feedback gebt.",
          [f'<a href="{E(x["link"])}" target="_blank" rel="noopener">{E(x["titel"])}</a> <span class="f">· {E(x["status"])}</span>' for x in _neu],
          "ia", ZIEL["ia"])
for x in (KAG or {}).get("punkte", []):
    ag_li(x["t"], E(x.get("h", "")), [f'<a href="{E(l["link"])}" target="_blank" rel="noopener">{E(l["titel"])}</a>' for l in x.get("links", [])],
          x.get("ziel"), ZIEL.get(x.get("ziel"), ""), "schwer")
for x in SCHWER.get(naechster.isoformat(), []):
    _pk = [(f'<b>{E(a)}:</b> {E(b)}' if b else E(a)) for a, _, b in (y.partition(": ") for y in x.get("punkte", []))]
    ag_li(x["t"], E(x.get("h", "")), _pk + [f'<a href="{E(l["link"])}" target="_blank" rel="noopener">{E(l["titel"])}</a>' for l in gruppe_links(x.get("links_gruppe")) + x.get("links", [])], x.get("ziel"), ZIEL.get(x.get("ziel"), ""), "schwer", '<span class="tag jf">Schwerpunkt</span>')
for x in ([] if KAG else akt.get("jf", [])):
    ag_li(x["t"], E(x.get("h", "")), (), x.get("ziel"), ZIEL.get(x.get("ziel"), ""), "", f'<span class="tag">{E(akt["name"])}</span>')
if offen and not KAG:
    _jf = [x for x in offen if x["jf"]] or offen[:3]
    ag_li(f'{plural(len(offen), "offene Frage", "offene Fragen")} klären',
          (f'{plural(len(_jf), "gehört", "gehören")} in diesen Termin. ' if any(x["jf"] for x in offen) else "")
          + f'Dazu {plural(len(freigabe), "Entscheidung wartet", "Entscheidungen warten")} auf eure Freigabe.',
          [f'{E(x["titel"])} <span class="f">· liegt bei {E(x["liegt"])}</span>' for x in _jf[:3]], "entscheidungen", ZIEL["entscheidungen"])
if euch and not KAG:
    ag_li("Was wir von euch brauchen", plural(len(euch), "Aufgabe", "Aufgaben") + " bei euch" + (f", {n_ueber} davon überfällig." if n_ueber else "."),
          [E(x["text"]) + (f' <span class="f{" ueber" if _ueber(x) else ""}">· {"überfällig seit" if _ueber(x) else "bis"} {tag(x["bis"])}</span>' if x.get("bis") else "") for x in euch[:4]],
          "aufgaben", ZIEL["aufgaben"])
_bis = []
for x in KS["termine"]:
    if x["datum"] and naechster < d(x["datum"]) <= danach: _bis.append((d(x["datum"]), f'<span class="f">{E(x["wann"])}</span> {E(x["text"])}'))
if WEG:
    for s in WEG["straenge"]:
        for x in s["schritte"]:
            v, b = d(x["von"]), d(x["bis"])
            if x["art"] != "jf" and naechster < v <= danach:
                _bis.append((v, f'<span class="f">{spanne(v, b)}</span> {E(s["name"])}: {E(x["t"])}'))
ag_li(f"Bis zum Jour fixe am {tag(danach)}", "Was bis zum nächsten Termin passiert.", [t for _, t in sorted(_bis, key=lambda y: y[0])],
      "weg" if WEG else None, ZIEL["weg"])
_tl = []
for x in jf_alle[_i:_i + 3]:
    sp = SCHWER.get(x.isoformat())
    _tl.append((x, f'<li class="jfz"><span class="w">{wtag(x)}</span><span>Jour fixe {jf_nr[x]}, {E(jf_zeit(x))}' + (f' · {E(sp[0]["t"])}' if sp else "") + "</span></li>"))
for x in KS["termine"]:
    if x["datum"] and d(x["datum"]) >= heute:
        _tl.append((d(x["datum"]), f'<li><span class="w">{E(x["wann"])}</span><span>{E(x["text"])}' + (f'<br>{wer_chip(x["wer"])}' if x.get("wer") == "euch" else "") + "</span></li>"))
_tl = "".join(t for _, t in sorted(_tl, key=lambda y: y[0])[:8])
# Arbeitsergebnisse: Prototyp (kunden-stand.json → "arbeitsergebnisse") plus die Artefakte der Informationsarchitektur
_ae = KS.get("arbeitsergebnisse", []) + (KS.get("informationsarchitektur") or {}).get("artefakte", [])
_ae_box = (f'<div class="card box ae"><h3>Arbeitsergebnisse</h3><ul class="ael">'
           + "".join(f'<li><a href="{E(x["link"])}" target="_blank" rel="noopener">{E(x["titel"])}</a></li>' for x in _ae) + "</ul></div>") if _ae else ""
sek_jf = (f'<section class="sek" id="jourfixe">' + kopf(f"Nächster Jour fixe · Nr. {jf_nr[naechster]}", f'{WTL[naechster.weekday()]}, {tag(naechster)}, {E(jf_zeit(naechster))} Uhr',
          (E(KAG["sub"]) + (f' <a href="{E(KAG["link"]["link"])}" target="_blank" rel="noopener">{E(KAG["link"]["titel"])}</a>' if KAG.get("link") else "")) if KAG else
          "Die Agenda ergibt sich aus Phase und Stand: feste Punkte in jedem Termin, dazu der Schwerpunkt dieser Woche. Jeder Punkt führt zu den Details weiter unten.")
          + f'<div class="jfl"><ol class="ag">{"".join(ag)}</ol><div class="seite">{_ae_box}<div class="card box"><h3>Termine</h3><ul class="tl">{_tl}</ul></div></div></div></section>')

# ---------- Weg zur Übergabe ----------
sek_weg = ""
if WEG:
    v0, b0 = d(WEG["von"]), d(WEG["bis"])
    tage = [v0 + dt.timedelta(days=i) for i in range((b0 - v0).days + 1) if (v0 + dt.timedelta(days=i)).weekday() < 5]
    jf_tage = {x["von"] for s in WEG["straenge"] for x in s["schritte"] if x["art"] == "jf"}
    g = []
    _wk = {}
    for i, x in enumerate(tage): _wk.setdefault(x.isocalendar()[1], []).append(i)
    for kw, idx in _wk.items(): g.append(f'<div class="kw" style="grid-row:1;grid-column:{idx[0] + 2}/span {len(idx)}">KW {kw}</div>')
    for i, x in enumerate(tage):
        cls = ("heute " if x == heute else "") + ("jft" if x.isoformat() in jf_tage else "")
        g.append(f'<div class="tg {cls}" style="grid-row:2;grid-column:{i + 2}">{"heute" if x == heute else WT[x.weekday()]}<br><b>{x.strftime("%d.")}</b></div>')
    wl = ""
    for r, s in enumerate(WEG["straenge"], 3):
        g.append(f'<div class="zn" style="grid-row:{r};grid-column:1">{E(s["name"])}<span>{E(s["sub"])}</span></div>')
        li = ""
        for x in s["schritte"]:
            v, b = max(d(x["von"]), v0), min(d(x["bis"]), b0)
            si = next(i for i, y in enumerate(tage) if y >= v); ei = max(i for i, y in enumerate(tage) if y <= b)
            vb = " vorbei" if b < heute else ""
            g.append(f'<div class="blk {x["art"]}{vb}" style="grid-row:{r};grid-column:{si + 2}/{ei + 3}"><b>{E(x["t"])}</b>{E(x.get("h", ""))}</div>')
            li += f'<li class="{x["art"]}"><span class="w">{spanne(v, b)}</span><span><b>{E(x["t"])}</b> {E(x.get("h", ""))}</span></li>'
        wl += f'<div><h3>{E(s["name"])}<span>{E(s["sub"])}</span></h3><ol>{li}</ol></div>'
    _hi = next((i for i, y in enumerate(tage) if y >= heute), None)
    if _hi is not None and v0 <= heute:
        g.append(f'<div class="now" style="grid-row:2/{3 + len(WEG["straenge"])};grid-column:{_hi + 2}" aria-hidden="true"></div>')
    leg = ('<ul class="leg"><li><i style="background:#e2f0d2"></i>erarbeiten</li><li><i style="background:var(--ink)"></i>Jour fixe mit euch</li>'
           '<li><i style="border:1.5px dashed #8c918a"></i>externer Blick</li><li><i style="background:var(--amber-soft)"></i>justieren und ausarbeiten</li>'
           '<li><i style="background:var(--brand)"></i>Übergabe</li><li><i style="background:var(--red);width:3px"></i>heute</li></ul>')
    sek_weg = (f'<section class="sek" id="weg">' + kopf("", "Timeline", E(WEG["sub"]))
               + f'<div class="card weg"><div class="wg" style="--n:{len(tage)}">{"".join(g)}</div>{leg}<div class="wl">{wl}</div></div></section>')

# ---------- Entscheidungen ----------
def ek(x):
    return (f'<article class="card ek"><div class="id"><span>{E(x["id"])}</span><span>{E(x["cluster"])}</span>' + ('<span class="tag jf">im Jour fixe</span>' if x["jf"] else "")
            + f'</div><h3>{E(x["titel"])}</h3>' + (f'<p>{E(x["hinweis"])}</p>' if x["hinweis"] else "") + f'<p class="lb">Liegt bei <b>{E(x["liegt"])}</b></p></article>')
def dl_liste(xs):
    o, grp = "", None
    for x in sorted(xs, key=lambda y: (y["cluster"], int(y["id"][3:]))):
        if x["cluster"] != grp: o += f'<li class="grp">{E(x["cluster"])}</li>'; grp = x["cluster"]
        o += f'<li class="e"><span class="i">{E(x["id"])}</span><span>{E(x["titel"])}</span>{wer_chip(x["wer"])}</li>'
    return f'<ul class="dl">{o}</ul>'
_z = (f'<ul class="zahlen"><li><i class="dot"></i><b>{len(bestaetigt)}</b> bestätigt</li><li><i class="dot ring"></i><b>{len(freigabe)}</b> zur Freigabe</li>'
      f'<li><i class="dot d-orange"></i><b>{len(offen)}</b> offen</li></ul>')
sek_ent = (f'<section class="sek" id="entscheidungen">' + kopf("", "Entscheidungen",
           "Aus unserem gemeinsamen Entscheidungslog. Zur Freigabe heißt: gemeinsam erarbeitet, eure Freigabe steht aus. Bestätigt heißt: von euch freigegeben.")
           + _z + f'<div class="ent">{"".join(ek(x) for x in offen)}</div>'
           + (f'<details class="card mehr"><summary>{plural(len(freigabe), "Entscheidung wartet", "Entscheidungen warten")} auf eure Freigabe <span class="muted">nach Bereich</span></summary>{dl_liste(freigabe)}</details>' if freigabe else "")
           + (f'<details class="card mehr"><summary>{len(bestaetigt)} bestätigt <span class="muted">nach Bereich</span></summary>{dl_liste(bestaetigt)}</details>' if bestaetigt else "")
           + "</section>")

# ---------- Aufgaben ----------
def zl_euch(x):
    r = faellig(x) + tk(x.get("url"))
    return (f'<li><span>{E(x["text"])}{aufg_links(x)}</span><span class="r">{r or "<span>ohne Ticket</span>"}</span>'
            f'<span class="th">{E(TNAME.get(x["thema"], ""))}' + (" · gemeinsam" if x["wer"] == "gemeinsam" else "") + "</span></li>")
def zl_uns(x):
    return (f'<li><span>{E(x["text"])}{aufg_links(x)}</span><span class="r">' + (f'<span>{E(x["st"])}</span>' if x.get("st") else "") + (tk(x.get("url")) or "<span>ohne Ticket</span>")
            + f'</span><span class="th">{E(TNAME.get(x["thema"], ""))}</span></li>')
sek_auf = (f'<section class="sek" id="aufgaben">' + kopf("", "Aufgaben", "Live aus ClickUp. Bei euch steht Überfälliges oben.")
           + f'<div class="auf"><div class="card spalte"><h3><i class="dot d-orange"></i>Bei euch<span class="n">{len(euch)}</span></h3><ul class="zl">'
           + ("".join(zl_euch(x) for x in euch) or '<li class="leer">Gerade nichts offen.</li>')
           + f'</ul></div><div class="card spalte"><h3><i class="dot" style="--c:var(--ink)"></i>Bei uns<span class="n">{len(uns)}</span></h3><ul class="zl">'
           + ("".join(zl_uns(x) for x in uns) or '<li class="leer">Gerade nichts offen.</li>') + "</ul></div></div></section>")

# ---------- Lieferungen ----------
_lc = "".join(f'<a class="card lc" href="{E(x["link"])}" target="_blank" rel="noopener"><span class="m">' + ('<span class="tag neu">neu</span>' if d(x["datum"]) >= seit else "")
              + f'<span>{tag(d(x["datum"]))}</span><span>·</span><span>{E(x["status"])}</span></span><h3>{E(x["titel"])}</h3><p>{E(x["text"])}</p><span class="go">Ansehen</span></a>' for x in LF)
sek_lief = (f'<section class="sek" id="lieferungen">' + kopf("Lieferungen", "Was bei euch liegt", "Unsere Arbeitsstände zum Ansehen und Kommentieren, neueste zuerst.")
            + f'<div class="lief">{_lc}</div></section>') if LF else ""

# ---------- Informationsarchitektur: feste Links, gepflegt in kunden-stand.json unter „informationsarchitektur“ ----------
IA = KS.get("informationsarchitektur") or {}
_ia = "".join(f'<a class="card lc" href="{E(x["link"])}" target="_blank" rel="noopener"><span class="m"><span>{E(x["art"])}</span><span>·</span><span>{E(x["stand"])}</span></span>'
              f'<h3>{E(x["titel"])}</h3><p>{E(x["text"])}</p><span class="go">Öffnen</span></a>' for x in IA.get("artefakte", []))
sek_ia = (f'<section class="sek" id="ia">' + kopf("", "Informationsarchitektur", E(IA.get("sub", "")))
          + f'<div class="lief">{_ia}</div></section>') if _ia else ""

# ---------- Themen ----------
rows, tpl = "", ""
for t in TH:
    evs = [x for x in EV if x["thema"] == t["id"]]
    xs = [x for x in euch + uns if x["thema"] == t["id"]]
    n = {w: sum(x["wer"] == w for x in xs) for w in ("euch", "gemeinsam", "uns")}
    wer = "".join(chip(f'{n[w]} {WER[w]}' if w != "gemeinsam" else f'{n[w]} gemeinsam', "w-" + w) for w in ("euch", "gemeinsam", "uns") if n[w])
    rows += (f'<button type="button" class="row" data-detail="th-{t["id"]}"><b>{E(t["titel"])}</b><span class="st">{E(t["stand"])}</span>'
             f'<span class="wer">{wer or "<span class=muted>nichts offen</span>"}</span><span class="zul">' + (f'zuletzt {tag(d(evs[0]["datum"]))}' if evs else "") + "</span></button>")
    nx = "".join(f'<li>{wer_chip(x["wer"])}<span>{E(x["text"])}</span><span class="x2">'
                 + " · ".join(y for y in (faellig(x), E(x.get("st") or ""), tk(x.get("url"))) if y) + "</span></li>" for x in xs)
    zu = "".join(f'<li><span class="w">{tag(d(x["datum"]))}</span><span>{E(x["text"])}{links_ev(x)}</span></li>' for x in evs[:6])
    tpl += (f'<template id="d-th-{t["id"]}"><div class="dk"><p class="label dl0">Thema</p><h3>{E(t["titel"])}</h3><p class="dsub">{E(t["stand"])}</p>'
            + (f'<div class="blk2"><p class="lab">Als Nächstes</p><ul>{nx}</ul></div>' if nx else "")
            + (f'<div class="blk2"><p class="lab">Zuletzt passiert</p><ul class="zu2">{zu}</ul></div>' if zu else "") + "</div></template>")
sek_th = (f'<section class="sek" id="themen">' + kopf("Themen", "Wo steht was", "Je Thema der Stand und wer als Nächstes dran ist. Ein Klick zeigt Details und was zuletzt passiert ist.")
          + f'<div class="card rows">{rows}</div>{tpl}</section>')

# ---------- Ergebnisse aus dem Angebot ----------
LP = R["leistung"]["pos"]; erows, etpl = "", ""
for bl in R["bloecke"]:
    erows += f'<div class="grp">{E(bl["name"])}</div>'
    for n in bl["nr"]:
        e = epics.get(n); p = LP.get(str(n), {}); k = e["k"] if e else "offen"
        erows += (f'<button type="button" class="row" data-detail="erg-{n}"><span class="n">{n}</span><div><b>{E(R["ergebnis"].get(str(n), p.get("e", "")))}</b>'
                  f'<span>{E(p.get("l", ""))}</span></div>{chip(k, STC.get(k, "s-offen"))}<span class="mehr-p">Details</span></button>')
        hin = R.get("hinweis", {}).get(str(n), "")
        etpl += (f'<template id="d-erg-{n}"><div class="dk"><p class="label dl0">Deliverable {n} · {E(bl["name"])}</p><h3>{E(R["ergebnis"].get(str(n), ""))}</h3>'
                 f'<p class="dsub">{E(p.get("s", ""))}</p><div class="blk2"><p class="lab">Umfang und wann es fertig ist</p><p>{E(R["scope"].get(str(n), ""))}</p></div>'
                 + (f'<div class="blk2"><p class="lab">Gemeinsam klären</p><p>{E(p["k"])}</p></div>' if p.get("k") else "")
                 + f'<div class="blk2"><p class="lab">Stand</p><p>{chip(k, STC.get(k, "s-offen"))}' + (f' {E(hin)}' if hin else "") + "</p></div></div></template>")
sek_erg = (f'<section class="sek" id="ergebnisse">' + kopf("", "Deliverables", "So haben wir das Angebot in unserer Planung abgebildet. Ein Klick zeigt Umfang, offene Punkte und Stand.")
           + f'<div class="card rows erg">{erows}</div>{etpl}</section>')

# ---------- Verlauf ----------
def vl_li(x):
    return (f'<li data-typ="{x["typ"]}"><span class="w">{tag(d(x["datum"]))}</span><span class="q">{SRC.get(x["typ"], "")}</span>'
            f'<span>{E(x["text"])}{links_ev(x)} <span class="th">· {E(TNAME.get(x["thema"], ""))}</span></span></li>')
_flt = '<div class="flt" role="group" aria-label="Quelle">' + "".join(
    f'<button type="button" data-f="{k}" aria-pressed="{str(k == "alle").lower()}">{v}</button>' for k, v in [("alle", "Alle"), ("termin", "Termine"), ("mail", "Mails"), ("ticket", "Tickets"), ("lieferung", "Lieferungen")]) + "</div>"
_alt = [x for x in EV if d(x["datum"]) < seit]
sek_vl = (f'<section class="sek" id="verlauf">' + kopf("Verlauf", "Was passiert ist", "Termine, Mails, Tickets und Lieferungen, neueste zuerst. Mails nennen wir mit Betreff, sie liegen in euren Postfächern.")
          + _flt + f'<div class="card" style="margin-top:14px"><p class="label" style="padding:16px 24px 4px">Seit dem letzten Jour fixe am {tag(seit)}</p><ul class="vl">'
          + ("".join(vl_li(x) for x in _seit_ev) or '<li><span></span><span></span><span class="muted">Noch nichts Neues.</span></li>') + "</ul></div>"
          + (f'<details class="card mehr vl-alt"><summary>Davor <span class="muted">{len(_alt)} Einträge</span></summary><ul class="vl">{"".join(vl_li(x) for x in _alt)}</ul></details>' if _alt else "")
          + "</section>")

# ---------- Seite ----------
SEK = [("jourfixe", "Jour fixe", sek_jf), ("weg", "Timeline", sek_weg), ("entscheidungen", "Entscheidungen", sek_ent), ("aufgaben", "Aufgaben", sek_auf),
       ("ia", "Informationsarchitektur", sek_ia), ("ergebnisse", "Deliverables", sek_erg)]
SEK = [s for s in SEK if s[2] and s[0] not in AUS]
snav = '<nav class="snav" aria-label="Abschnitte"><div class="wrap"><ul>' + "".join(f'<li><a href="#{i}">{E(n)}</a></li>' for i, n, _ in SEK) + "</ul></div></nav>"
_lg = {}
for x in KS.get("links", []): _lg.setdefault(x["gruppe"], []).append(x)
fuss = ('<footer class="fuss"><div class="wrap"><p class="label">Links und Ablage</p><div class="lks">'
        + "".join(f'<div><h3>{E(g)}</h3><ul>' + "".join(f'<li><a href="{E(x["link"])}" target="_blank" rel="noopener">{E(x["titel"])}</a></li>' for x in xs) + "</ul></div>" for g, xs in _lg.items())
        + f'</div><div class="fz"><span>Ansprechpartner: Kevin Owusu, 360VIER. {E(P["hinweis"])}</span><img class="logo" src="{_logo}" alt="360VIER"></div></div></footer>')
css = (VOR / "stil.css").read_text(); js = (VOR / "seite.js").read_text()
page = ('<title>Projektstand synava medavis</title>\n'
        '<meta name="claude:search" content="Projektübersicht zum Website-Relaunch von medavis.de für den gemeinsamen Jour fixe: Phase und Zeitplan, '
        'Agenda, offene Entscheidungen, Aufgaben, Arbeitsstände der Informationsarchitektur und Deliverables. Dunkler Einstieg, danach helle Karten, '
        'die sich für Details aufklappen lassen. Auch Projektdashboard oder Statusseite.">\n<meta name="claude:viewport-fit-sides" content="cover">\n'
        '<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
        '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Jost:wght@400;500;600&display=swap">\n'
        f'<style>\n{css}</style>\n<main>\n{hero}\n{snav}\n<div class="wrap">{"".join(s for _, _, s in SEK)}</div>\n</main>\n{fuss}\n'
        '<aside id="detail" hidden aria-live="polite"><button type="button" class="x" aria-label="Details schließen">×</button><div id="detailBody"></div></aside>\n'
        f'<script>\n{js}</script>')

# ---------- Schutzprüfung ----------
_txt = re.sub(r"<[^>]+>", " ", page.split("<main>", 1)[1])
# Vornamen von Personen stehen nur als SHA-256-Prüfsumme (klein geschrieben) in regeln.json, weil das Repo öffentlich ist.
_schutz = set(R.get("schutz_hashes", []))
_verboten = sorted({w for w in re.findall(r"\w+", _txt) if hashlib.sha256(w.lower().encode()).hexdigest() in _schutz})
_verboten += [m for m in re.findall(r"\d+(?:,\d+)?\s*(?:h\b|Std|Stunden|€|EUR|Euro|%|Prozent|PT\b)", _txt)]
if _verboten:
    raise SystemExit("SCHUTZ: nicht geschrieben, Kundenseite enthält " + ", ".join(sorted(set(_verboten))))
_kopf = ('<!doctype html>\n<html lang="de"><head><meta charset="utf-8"><meta name="viewport" '
         'content="width=device-width,initial-scale=1,viewport-fit=cover"><meta name="robots" content="noindex,nofollow">\n')
_voll = _kopf + page[page.index("<title>"):].replace("\n<main>", "\n</head><body>\n<main>", 1) + "\n</body></html>\n"
if VORSCHAU:
    (HERE / "vorschau.html").write_text(_voll)
    (HERE / "vorschau-artefakt.html").write_text(page)  # gleiche Seite ohne Dokumentgerüst, zum Teilen als privates Artefakt
    print(f"ok (Vorschau): vorschau.html, Stand {stand}, nächster Jour fixe {tag(naechster)}, {len(offen)} offen, {len(freigabe)} zur Freigabe, {len(euch)} bei euch, {len(beantwortet)} mit eurer Rückmeldung")
    sys.exit(0)
(HERE / "kundensicht.html").write_text(page)  # Artefakt-Fassung (ohne Dokumentgerüst)
(HERE / "index.html").write_text(_voll)  # öffentliche Seite (GitHub Pages)
print(f"ok: {len(epics)} Ergebnisse, Stand {stand}, nächster Jour fixe {tag(naechster)}, {len(offen)} offen, {len(freigabe)} zur Freigabe, {len(euch)} bei euch, {len(beantwortet)} mit eurer Rückmeldung")
