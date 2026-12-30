#!/usr/bin/env python3
"""Write the made-up sample data in data/: a fictional traveller, invented airlines, drawn pictures.

    pip install playwright pillow      # plus Google Chrome; only needed to draw the pictures
    python3 demo/make_demo.py

This overwrites data/, so don't run it once your own flights are in there.
"""
import io
import json
import math
import random
from datetime import date, timedelta
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

import scenes

DATA = Path(__file__).resolve().parent.parent / "data"
rng = random.Random(7)

# code|airport|city|country|lat|lon
AIRPORTS = """CPH|Copenhagen|Copenhagen|Denmark|55.618|12.656
AMS|Schiphol|Amsterdam|Netherlands|52.309|4.764
ARN|Arlanda|Stockholm|Sweden|59.652|17.919
ATH|Athens|Athens|Greece|37.936|23.944
ATL|Hartsfield-Jackson|Atlanta|USA|33.637|-84.428
AUH|Zayed|Abu Dhabi|UAE|24.433|54.651
BCN|El Prat|Barcelona|Spain|41.297|2.078
BER|Brandenburg|Berlin|Germany|52.367|13.503
BKK|Suvarnabhumi|Bangkok|Thailand|13.690|100.750
BOG|El Dorado|Bogota|Colombia|4.702|-74.147
BOS|Logan|Boston|USA|42.364|-71.005
BRU|Brussels|Brussels|Belgium|50.901|4.484
BUD|Budapest|Budapest|Hungary|47.437|19.256
CAI|Cairo|Cairo|Egypt|30.122|31.406
CDG|Charles de Gaulle|Paris|France|49.010|2.548
CPT|Cape Town|Cape Town|South Africa|-33.965|18.602
DEL|Indira Gandhi|Delhi|India|28.566|77.103
DOH|Hamad|Doha|Qatar|25.273|51.608
DUB|Dublin|Dublin|Ireland|53.421|-6.270
DXB|Dubai|Dubai|UAE|25.253|55.364
EDI|Edinburgh|Edinburgh|UK|55.950|-3.373
EZE|Ezeiza|Buenos Aires|Argentina|-34.822|-58.536
FCO|Fiumicino|Rome|Italy|41.800|12.239
FRA|Frankfurt|Frankfurt|Germany|50.033|8.571
GIG|Galeao|Rio|Brazil|-22.810|-43.251
GRU|Guarulhos|Sao Paulo|Brazil|-23.436|-46.473
HEL|Vantaa|Helsinki|Finland|60.317|24.963
HKG|Hong Kong|Hong Kong|Hong Kong|22.308|113.915
HND|Haneda|Tokyo|Japan|35.549|139.780
ICN|Incheon|Seoul|South Korea|37.460|126.441
IST|Istanbul|Istanbul|Turkey|41.275|28.752
JFK|Kennedy|New York|USA|40.641|-73.778
JNB|Tambo|Johannesburg|South Africa|-26.137|28.246
KEF|Keflavik|Reykjavik|Iceland|63.985|-22.606
KUL|Kuala Lumpur|Kuala Lumpur|Malaysia|2.746|101.710
LAX|Los Angeles|Los Angeles|USA|33.942|-118.409
LHR|Heathrow|London|UK|51.470|-0.454
LIM|Jorge Chavez|Lima|Peru|-12.022|-77.114
LIS|Lisbon|Lisbon|Portugal|38.774|-9.134
MAD|Barajas|Madrid|Spain|40.472|-3.561
MEL|Tullamarine|Melbourne|Australia|-37.673|144.843
MEX|Benito Juarez|Mexico City|Mexico|19.436|-99.072
MIA|Miami|Miami|USA|25.793|-80.291
MUC|Munich|Munich|Germany|48.354|11.786
MXP|Malpensa|Milan|Italy|45.631|8.728
NBO|Jomo Kenyatta|Nairobi|Kenya|-1.319|36.928
NCE|Nice|Nice|France|43.658|7.216
ORD|O'Hare|Chicago|USA|41.979|-87.905
OSL|Gardermoen|Oslo|Norway|60.194|11.100
PRG|Vaclav Havel|Prague|Czechia|50.101|14.260
RAK|Menara|Marrakesh|Morocco|31.607|-8.036
SCL|Santiago|Santiago|Chile|-33.393|-70.786
SEA|Seattle-Tacoma|Seattle|USA|47.450|-122.309
SFO|San Francisco|San Francisco|USA|37.619|-122.375
SIN|Changi|Singapore|Singapore|1.359|103.989
SYD|Kingsford Smith|Sydney|Australia|-33.946|151.177
TOS|Tromso|Tromso|Norway|69.683|18.919
VIE|Vienna|Vienna|Austria|48.110|16.570
YUL|Trudeau|Montreal|Canada|45.471|-73.741
YVR|Vancouver|Vancouver|Canada|49.194|-123.184
YYZ|Pearson|Toronto|Canada|43.677|-79.631
ZRH|Zurich|Zurich|Switzerland|47.458|8.548"""
airports = {}
for line in AIRPORTS.splitlines():
    c, name, city, country, lat, lon = line.split("|")
    airports[c] = {"iata": c, "name": name, "city": city, "country": country, "lat": float(lat), "lon": float(lon)}

AIRLINES = {"NW": "Northwind", "KZ": "Kestrel", "PX": "Pelican", "LU": "Lumen Air", "OX": "Orbit"}

# Return trips: outbound stops, days away, class. Stops flown on the same day share a photo day.
TRIPS = [("LHR", 3, "Economy"), ("OSL", 2, "Economy"), ("DOH SIN", 12, "Business"), ("BCN", 5, "Economy"), ("JFK", 8, "Premium Economy"),
         ("ARN", 2, "Economy"), ("FRA HND", 14, "First"), ("NCE", 6, "Economy"), ("KEF", 5, "Economy"), ("AMS CPT", 13, "Business"),
         ("BER", 2, "Economy"), ("LIS", 7, "Economy"), ("LHR LAX", 10, "Business"), ("PRG", 3, "Economy"), ("TOS", 4, "Economy"),
         ("IST BKK", 16, "Business"), ("FCO", 5, "Premium Economy"), ("MAD EZE", 15, "Business"), ("ZRH", 3, "Private Jet"),
         ("EDI", 3, "Economy"), ("DXB SYD", 21, "First"), ("ATH", 8, "Economy"), ("AMS YVR", 11, "Premium Economy"),
         ("RAK", 6, "Economy"), ("LIS GIG", 12, "Business"), ("HEL ICN", 10, "Business"), ("VIE", 3, "Economy"), ("CDG NBO", 12, "Economy")]
# Which trips have pictures: destination -> the places drawn for it
PICTURED = {"SIN": ["skyline", "beach"], "HND": ["skyline", "mountains"], "CPT": ["mountains", "beach"], "LAX": ["beach", "skyline"],
            "TOS": ["aurora", "mountains"], "SYD": ["harbour", "beach"], "GIG": ["beach", "harbour"], "LIS": ["harbour"], "KEF": ["aurora"]}


def km(a, b):
    a, b, r = airports[a], airports[b], math.radians
    h = math.sin(r(b["lat"] - a["lat"]) / 2) ** 2 + math.cos(r(a["lat"])) * math.cos(r(b["lat"])) * math.sin(r(b["lon"] - a["lon"]) / 2) ** 2
    return round(12742 * math.asin(h ** .5))


flights, pictures = [], []
day = date(2019, 2, 3)
for stops, away, cabin in TRIPS:
    out = ["CPH", *stops.split()]
    carrier = rng.choice(list(AIRLINES))
    for when, chain, going in ((day, out, True), (day + timedelta(away), out[::-1], False)):
        for o, d in zip(chain, chain[1:]):
            k = km(o, d)
            flights.append({"date": str(when), "o": o, "d": d, "fn": f"{carrier}{rng.randint(20, 989)}", "cabin": cabin,
                            "intl": airports[o]["country"] != airports[d]["country"], "dur": round(35 + k / 13.6), "km": k})
        if going and chain[-1] in PICTURED:
            f, i = flights[-1], len(flights) - 1
            pictures += [(i, "boarding", f), (i, "window", f), (i, "cabin", f)]
            if cabin in ("Business", "First"):
                pictures += [(i, "champagne", f), (i, "lounge", f)]
            pictures += [(i, p, f) for p in PICTURED[chain[-1]]]
    day += timedelta(away + rng.randint(35, 120))

photos = DATA / "photos"
photos.mkdir(parents=True, exist_ok=True)
for old in photos.glob("*.jpg"):
    old.unlink()
index = []
with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome")
    tab = browser.new_page()
    for n, (i, kind, f) in enumerate(pictures):
        w, h, svg = scenes.draw(kind, random.Random(100 + n), f, airports)
        tab.set_viewport_size({"width": w, "height": h})
        tab.set_content(f"<style>body{{margin:0}}svg{{display:block}}</style>{svg}")
        name = f"demo-{n:02}-{kind}.jpg"
        Image.open(io.BytesIO(tab.screenshot())).convert("RGB").save(photos / name, quality=82)
        index.append({"f": name, "i": i, "c": kind if kind in ("boarding", "window", "cabin", "champagne", "lounge") else "place", "w": w, "h": h})
    browser.close()

write = lambda path, data: path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n")
write(DATA / "flights.json", {"flights": flights, "airports": airports})
write(DATA / "airlines.json", AIRLINES)
write(photos / "index.json", index)
write(photos / "removed.json", [])
print(f"{len(flights)} flights, {len(index)} pictures")
