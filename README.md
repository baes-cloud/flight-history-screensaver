# Flight history screensaver

Every flight you've ever taken, played back on the TV as a split-flap departures board. The board flips to a travel day, the route flies across a dotted world map, then your photos from that trip land on top in a pile. Then it picks another day.

![Photos from a trip piling up over the map](docs/screenshots/photos.png)

![A flight crossing the map](docs/screenshots/flying.png)

> **Everything in these pictures is made up.** The traveller, the flights and the airlines are invented, and the photos are drawn by a script. The airports are real places.

## Try it

You need Python 3. Nothing to install for the screensaver itself.

```bash
git clone https://github.com/baes-cloud/flight-history-screensaver
cd flight-history-screensaver
python3 server.py
```

Open http://127.0.0.1:8770/. Add `?speed=10` if you're the impatient type.

The map is centred on Europe. If your routes run off the edge, move the middle: `?lon=75` suits Australia and Asia, `?lon=-90` suits the Americas.

## Put your own flights in

```bash
pip install pillow
python3 admin.py
```

That opens an editor at http://127.0.0.1:8783/. It only answers the computer it runs on. You can edit, add and delete flights, name the airlines, upload photos, and drag photos from one flight to another. Every save leaves a timestamped copy in `data/backups/`.

![Editing flights](docs/screenshots/editor-flights.png)

![Filing photos under flights](docs/screenshots/editor-photos.png)

To start clean, use **Replace database** in the editor, or edit `data/flights.json` yourself:

```json
{
  "flights": [
    { "date": "2023-10-19", "fn": "LU795", "o": "DXB", "d": "SYD", "cabin": "First", "km": 12044, "dur": 921, "intl": true }
  ],
  "airports": {
    "DXB": { "iata": "DXB", "name": "Dubai", "city": "Dubai", "country": "UAE", "lat": 25.253, "lon": 55.364 },
    "SYD": { "iata": "SYD", "name": "Kingsford Smith", "city": "Sydney", "country": "Australia", "lat": -33.946, "lon": 151.177 }
  }
}
```

- `cabin` is one of `Private Jet`, `First`, `Business`, `Premium Economy`, `Economy`.
- Every airport you use needs an entry under `airports`. About 60 are in the sample. A flight with an unknown airport is skipped, with a note in the browser console.
- The board has three rows, so a day shows its first three flights.
- Only days with photos are played. Every flight still counts in the totals and stays on the map as a faint line.
- Days with an international Business or First flight come round more often. You paid for them.
- Photos refer to flights by position in the list. The editor keeps that straight when you delete a flight. If you edit the JSON by hand, add new flights at the end.

**Before you push a fork anywhere public:** `data/` is where your real travel history and photos go. Boarding passes carry booking codes too. Keep the fork private, or leave `data/` out of it.

## Put it on a TV

By default the page only answers the computer it runs on. To show it on another screen, open it to that screen's IP address:

```bash
python3 server.py --bind 0.0.0.0 --allow 192.168.1.50
```

**A computer plugged into the TV:** run Chrome in kiosk mode.

```bash
google-chrome --kiosk http://127.0.0.1:8770/
```

**Google TV or Android TV:** `android/` is a tiny screensaver app that loads the page. Build it with your server's address, install it, and select it with adb, because Google TV doesn't list third-party screensavers in its settings:

```bash
cd android
./gradlew assembleDebug -PpageUrl=http://192.168.1.10:8770/
adb connect 192.168.1.50
adb install -r app/build/outputs/apk/debug/app-debug.apk
adb shell settings put secure screensaver_components io.github.flighthistory/.FlightDream
```

On those TVs the page drops the slow zoom inside each photo and uses a lighter shadow, because the built-in browser can't keep up otherwise.

## What's here

| Part | What it does |
|---|---|
| `web/` | The screensaver: one HTML page, the world outlines and a font. Works without internet. |
| `server.py` | Serves the page and data. Standard library only. |
| `admin.py` | The local editor. |
| `data/` | Flights, airline names and photos. Ships with the made-up sample. |
| `demo/` | The script that invented the sample and drew the pictures. |
| `android/` | The Google TV screensaver app. |

If the server runs on another machine, set `FLIGHTS_REMOTE=user@server:path/to/data` when you start `admin.py` and each edit is copied there with rsync.

## Licences

The code and the sample pictures are [MIT](LICENSE). World outlines come from [Apache ECharts](https://echarts.apache.org/) 4.9.0 ([Apache 2.0](web/LICENSE-world-map.txt)). [Manrope](web/fonts/OFL-Manrope.txt) is under the SIL Open Font License.
