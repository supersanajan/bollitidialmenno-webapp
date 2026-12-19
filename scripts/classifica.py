"""Legge la classifica del girone dalla pagina FIP e scrive classifica/classifica.js.

Gira da solo su GitHub Actions (vedi .github/workflows/deploy.yml).
Scrive il file solo se la classifica è cambiata e passa tutti i controlli;
se la pagina FIP cambia forma, esce con errore e il sito resta com'era.
Solo libreria standard di Python.
"""
import datetime, html.parser, json, os, re, sys, urllib.request
from zoneinfo import ZoneInfo

URL = ("https://fip.it/risultati/?group=campionati-regionali&regione_codice=LO&comitato_codice=PBG"
       "&sesso=M&codice_campionato=1DM&codice_fase=1&codice_girone=85400")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "classifica", "classifica.js")
PRE = "window.BOLLITI_CLASSIFICA = "

# nome FIP -> nome usato dal sito (stessi nomi della classifica nel JSON privato)
TEAMS = [
    ("BOLLITI", "Bolliti Almenno"), ("SOVICO", "Basket Sovico"), ("CAMPAGNOLA", "Campagnola Don Bosco"),
    ("BIASSONO", "Basket Biassono"), ("MANDELLO", "D'Avino Mandello"), ("ROBBIATE", "Rhinos Robbiate"),
    ("TRIUGGIO", "Lambers Triuggio"), ("MAPELLO", "B3 Basket Mapello"), ("MALGRATE", "Aurora S. Francesco"),
    ("ROVAGNATE", "ARS Rovagnate"), ("BESANESE", "Pol. Besanese"), ("GALBIATE", "G.S. Due VI Galbiate"),
    ("CARPE DIEM", "Carpe Diem Basket"), ("MONTICELLESE", "Pol. Monticellese"),
]


class Tables(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(); self.tables = []; self.row = None; self.cell = None
    def handle_starttag(self, tag, attrs):
        if tag == "table": self.tables.append([])
        elif tag == "tr" and self.tables: self.row = []
        elif tag in ("td", "th") and self.row is not None: self.cell = ""
    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.cell is not None:
            self.row.append(re.sub(r"\s+", " ", self.cell).strip()); self.cell = None
        elif tag == "tr" and self.row is not None:
            self.tables[-1].append(self.row); self.row = None
    def handle_data(self, data):
        if self.cell is not None: self.cell += data


def fail(msg):
    print("ERRORE:", msg); sys.exit(1)


def name_for(fip):
    up = fip.upper()
    hits = [ours for key, ours in TEAMS if key in up]
    if len(hits) != 1: fail("squadra non riconosciuta: %r (aggiungila a TEAMS)" % fip)
    return hits[0]


def main():
    req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0 (bollitidialmenno.com; classifica automatica)",
                                               "Accept-Language": "it-IT,it"})
    page = urllib.request.urlopen(req, timeout=40).read().decode("utf-8", "replace")
    p = Tables(); p.feed(page)
    table = None
    for t in p.tables:
        head = [c.upper() for c in (t[0] if t else [])]
        if "PF" in head and "PS" in head and "G" in head: table = t; break
    if not table: fail("tabella della classifica completa non trovata (%d tabelle nella pagina)" % len(p.tables))
    head = [c.upper() for c in table[0]]
    col = {k: head.index(k) for k in ("SQUADRA", "PUNTI", "G", "V", "P", "PF", "PS")}
    rows = []
    for r in table[1:]:
        if len(r) < len(head): continue
        num = lambda k: int(r[col[k]])
        rows.append({"pos": int(r[0]), "team": name_for(r[col["SQUADRA"]]), "pts": num("PUNTI"), "g": num("G"),
                     "w": num("V"), "l": num("P"), "pf": num("PF"), "pa": num("PS")})
    # controlli: se qualcosa non torna, meglio non pubblicare
    if len(rows) != len(TEAMS): fail("righe trovate %d, attese %d" % (len(rows), len(TEAMS)))
    if sorted(r["team"] for r in rows) != sorted(t for _, t in TEAMS): fail("squadre doppie o mancanti")
    if [r["pos"] for r in rows] != list(range(1, len(rows) + 1)): fail("posizioni non in ordine")
    for r in rows:
        if r["pts"] != 2 * r["w"] or r["g"] != r["w"] + r["l"]: fail("numeri incoerenti per %s" % r["team"])
        r["us"] = r["team"] == "Bolliti Almenno"
    if sum(r["pf"] for r in rows) != sum(r["pa"] for r in rows): fail("punti fatti e subiti non tornano")

    old = None
    if os.path.exists(OUT):
        s = open(OUT, encoding="utf-8").read().strip()
        old = json.loads(s[len(PRE):].rstrip(";"))
    changed = not old or old.get("rows") != rows
    if changed:
        data = {"updated": datetime.datetime.now(ZoneInfo("Europe/Rome")).date().isoformat(),
                "after_round": max(r["g"] for r in rows),
                "source": "FIP, classifica letta in automatico (conta solo i risultati ufficiali)",
                "rows": rows}
        os.makedirs(os.path.dirname(OUT), exist_ok=True)
        with open(OUT, "w", encoding="utf-8") as f:
            f.write(PRE + json.dumps(data, ensure_ascii=False, indent=1) + ";\n")
    me = [r for r in rows if r["us"]][0]
    print("classifica %s · Bolliti %d° con %d punti (%d-%d)" % ("AGGIORNATA" if changed else "invariata", me["pos"], me["pts"], me["w"], me["l"]))
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f: f.write("changed=%s\n" % ("true" if changed else "false"))


if __name__ == "__main__":
    main()
