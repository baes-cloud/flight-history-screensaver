#!/usr/bin/env python3
"""Local editor for the flight history: flights, airline names and photos.

    python3 admin.py              # opens http://127.0.0.1:8783/
    python3 admin.py --no-open

Answers this computer only. Every save keeps a timestamped copy in data/backups/.
If the page server runs on another machine, set FLIGHTS_REMOTE to its data folder
(for example FLIGHTS_REMOTE=user@server:flight-history-screensaver/data) and each
edit is copied there with rsync.
"""
import argparse
import base64
import io
import json
import os
import shutil
import subprocess
import sys
import threading
import uuid
import webbrowser
from collections import Counter
from datetime import datetime
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from PIL import Image

DATA = Path(__file__).resolve().parent / "data"
PHOTOS = DATA / "photos"
BACKUPS = DATA / "backups"
PORT = 8783
REMOTE = os.environ.get("FLIGHTS_REMOTE", "")
CABINS = ["Private Jet", "First", "Business", "Premium Economy", "Economy"]
KINDS = ["favourite", "boarding", "champagne", "lounge", "cabin", "window", "place"]
FIELDS = ("date", "fn", "o", "d", "cabin", "km", "dur", "intl")
lock = threading.Lock()


def label(c):
    return "Private" if c == "Private Jet" else c.replace(" Economy", "")


def load(path, default):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return default


def save(path, data):
    """Timestamped copy first, then an atomic replace."""
    path = Path(path)
    BACKUPS.mkdir(exist_ok=True)
    if path.is_file():
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        shutil.copy2(path, BACKUPS / f"{path.stem}-{stamp}{path.suffix}")
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n")
    tmp.replace(path)


def flights_file():
    return load(DATA / "flights.json", {"flights": [], "airports": {}})


def airlines_file():
    return load(DATA / "airlines.json", {})


def photos_file(name):
    return load(PHOTOS / name, [])


def sync():
    """Copy edits to the running page server if FLIGHTS_REMOTE is set."""
    if not REMOTE:
        return True
    a = subprocess.run(["rsync", "-a", str(DATA / "flights.json"),
                        str(DATA / "airlines.json"), f"{REMOTE}/"],
                       capture_output=True)
    b = subprocess.run(["rsync", "-a", f"{PHOTOS}/", f"{REMOTE}/photos/"], capture_output=True)
    return a.returncode == b.returncode == 0


def valid_flight(f):
    return (isinstance(f, dict)
            and isinstance(f.get("date"), str) and isinstance(f.get("fn"), str)
            and isinstance(f.get("o"), str) and isinstance(f.get("d"), str)
            and f.get("cabin") in CABINS
            and isinstance(f.get("km"), (int, float)) and not isinstance(f.get("km"), bool)
            and isinstance(f.get("intl"), bool))


# ------------------------------------------------------------------- edits
def edit_flight(i, field, value):
    with lock:
        d = flights_file()
        if not 0 <= i < len(d["flights"]):
            return {"ok": False, "error": "No such flight"}
        if field not in FIELDS:
            return {"ok": False, "error": "Unknown field"}
        if field == "cabin" and value not in CABINS:
            return {"ok": False, "error": "Unknown class"}
        if field == "intl":
            value = bool(value)
        if field in ("km", "dur"):
            try:
                value = int(float(value))
            except (TypeError, ValueError):
                return {"ok": False, "error": "Needs a number"}
        if field in ("date", "fn", "o", "d") and not isinstance(value, str):
            return {"ok": False, "error": "Needs text"}
        d["flights"][i][field] = value
        save(DATA / "flights.json", d)
        return {"ok": True, "synced": sync(), "note": "Flight saved"}


def add_flight(f):
    if not valid_flight(f):
        return {"ok": False, "error": "Fill in date, flight, from, to, class and km"}
    with lock:
        d = flights_file()
        d["flights"].append({k: f.get(k) for k in FIELDS})
        save(DATA / "flights.json", d)
        return {"ok": True, "synced": sync(), "note": "Flight added"}


def delete_flight(i):
    """Remove a flight and keep every photo pointing at a flight that still exists."""
    with lock:
        d = flights_file()
        if not 0 <= i < len(d["flights"]):
            return {"ok": False, "error": "No such flight"}
        d["flights"].pop(i)
        n = len(d["flights"])
        fallback = max(0, min(i, n - 1))
        idx, rm = photos_file("index.json"), photos_file("removed.json")
        moving = [p for p in idx if p["i"] == i]
        idx = [p for p in idx if p["i"] != i]
        rm = rm + moving
        for name, entries in (("index.json", idx), ("removed.json", rm)):
            kept = []
            for p in entries:
                if p["i"] == i:
                    p["i"] = fallback
                elif p["i"] > i:
                    p["i"] -= 1
                if n and 0 <= p["i"] < n:
                    kept.append(p)
            save(PHOTOS / name, kept)
        save(DATA / "flights.json", d)
        return {"ok": True, "synced": sync(),
                "note": f"Flight deleted, {len(moving)} photos moved to the removed list"}


def replace_database(text):
    d = json.loads(text)
    if not isinstance(d, dict) or not isinstance(d.get("flights"), list) or not isinstance(d.get("airports"), dict):
        return {"ok": False, "error": "Need an object with flights and airports"}
    if not all(valid_flight(f) for f in d["flights"]):
        return {"ok": False, "error": "One or more flights are missing fields or use an unknown class"}
    n = len(d["flights"])
    with lock:
        idx, rm = photos_file("index.json"), photos_file("removed.json")
        stray = [p for p in idx if not 0 <= p["i"] < n]
        idx = [p for p in idx if 0 <= p["i"] < n]
        for p in stray:
            p["i"] = max(0, n - 1)
        if n:
            rm = rm + stray
        for name, entries in (("index.json", idx), ("removed.json", rm)):
            save(PHOTOS / name, [p for p in entries if 0 <= p["i"] < n] if n else [])
        save(DATA / "flights.json", d)
        return {"ok": True, "synced": sync(),
                "note": f"Database replaced: {n} flights, {len(stray)} photos with no flight moved off the TV"}


def set_airlines(mapping):
    if not isinstance(mapping, dict) or any(not isinstance(k, str) or not isinstance(v, str)
                                            for k, v in mapping.items()):
        return {"ok": False, "error": "Need code to name text"}
    with lock:
        save(DATA / "airlines.json", mapping)
        return {"ok": True, "synced": sync(), "note": "Airlines saved"}


def toggle_photo(name, removed):
    with lock:
        src, dst = ("index.json", "removed.json") if removed else ("removed.json", "index.json")
        a, b = photos_file(src), photos_file(dst)
        moving = [p for p in a if p["f"] == name]
        if not moving:
            return {"ok": False, "error": "Photo not found in that list"}
        save(PHOTOS / dst, b + moving)
        save(PHOTOS / src, [p for p in a if p["f"] != name])
        return {"ok": True, "synced": sync(),
                "note": "Photo hidden from the TV" if removed else "Photo back on the TV"}


def delete_photo(name):
    with lock:
        for source in ("index.json", "removed.json"):
            save(PHOTOS / source, [p for p in photos_file(source) if p["f"] != name])
        (PHOTOS / Path(name).name).unlink(missing_ok=True)
        return {"ok": True, "synced": sync(), "note": "Photo and file deleted"}


def move_photos(names, to):
    """Re-file photos on another flight, whether they are showing or hidden."""
    with lock:
        if not 0 <= to < len(flights_file()["flights"]):
            return {"ok": False, "error": "No such flight"}
        names = set(names)
        moved = 0
        for source in ("index.json", "removed.json"):
            entries = photos_file(source)
            changed = False
            for p in entries:
                if p["f"] in names and p["i"] != to:
                    p["i"] = to
                    moved += 1
                    changed = True
            if changed:
                save(PHOTOS / source, entries)
        return {"ok": True, "synced": sync(), "note": f"Moved {moved} photo(s) to that flight"}


def set_many(names, removed):
    with lock:
        names = set(names)
        src, dst = ("index.json", "removed.json") if removed else ("removed.json", "index.json")
        a, b = photos_file(src), photos_file(dst)
        moving = [p for p in a if p["f"] in names]
        if not moving:
            return {"ok": False, "error": "None of those photos were in that list"}
        save(PHOTOS / dst, b + moving)
        save(PHOTOS / src, [p for p in a if p["f"] not in names])
        return {"ok": True, "synced": sync(),
                "note": f"{len(moving)} photo(s) {'hidden' if removed else 'back on the TV'}"}


def add_photos(files, i, kind):
    """Upload local images (base64 from the page) and file them under one flight."""
    if kind not in KINDS:
        return {"ok": False, "error": "Unknown photo kind"}
    with lock:
        if not 0 <= i < len(flights_file()["flights"]):
            return {"ok": False, "error": "No such flight"}
        idx, rm = photos_file("index.json"), photos_file("removed.json")
        added = []
        for item in files:
            try:
                raw = base64.b64decode(item["data"], validate=True)
                im = Image.open(io.BytesIO(raw)).convert("RGB")
            except (KeyError, ValueError, OSError):
                continue
            im.thumbnail((1400, 1100))
            name = uuid.uuid4().hex + ".jpg"
            im.save(PHOTOS / name, quality=84)
            rm = [p for p in rm if p["f"] != name]
            idx.append({"f": name, "i": i, "c": kind, "w": im.width, "h": im.height})
            added.append(name)
        save(PHOTOS / "index.json", idx)
        save(PHOTOS / "removed.json", rm)
        return {"ok": True, "synced": sync(), "note": f"Added {len(added)} photo(s) to that flight"}


# ------------------------------------------------------------------- page
STYLE = """<style>
body{margin:0;background:#1E2326;color:#EDF2EF;font:14px Manrope,system-ui,sans-serif}
header{position:sticky;top:0;z-index:3;background:#293034;border-bottom:1px solid #3F494E;padding:11px 20px;
       display:flex;gap:12px;align-items:center;flex-wrap:wrap}
header b{font-size:18px;letter-spacing:-.02em}
.tab{border:1px solid #3F494E;background:none;color:#A7B4B1;padding:7px 14px;border-radius:7px;cursor:pointer;font:inherit}
.tab.on{background:#8CBDB5;color:#12201E;border-color:#8CBDB5;font-weight:800}
#status{color:#A7B4B1;margin-left:auto;max-width:46vw}
main{padding:10px 20px 90px}
h2{font-size:14px;color:#A7B4B1;text-transform:uppercase;letter-spacing:.14em;margin:22px 0 8px}
h3{font-size:14px;margin:24px 0 9px}h3 small{color:#A7B4B1;font-weight:400;margin-left:8px}
button.act,.act{background:#333B40;color:#EDF2EF;border:1px solid #3F494E;border-radius:6px;padding:6px 11px;cursor:pointer;font:inherit}
button.act:hover,.act:hover{border-color:#8CBDB5}
#grid{max-height:62vh;overflow:auto;border:1px solid #3F494E;border-radius:8px}
table{border-collapse:collapse;width:100%}
th,td{padding:4px 6px;border-bottom:1px solid #3F494E;white-space:nowrap}
th{color:#A7B4B1;font-size:11px;text-transform:uppercase;letter-spacing:.08em;position:sticky;top:0;background:#293034;z-index:1}
input,select,textarea{background:#293034;border:1px solid #3F494E;color:#EDF2EF;border-radius:5px;padding:4px 6px;font:13px Manrope,sans-serif}
input:focus,select:focus,textarea:focus{outline:1px solid #8CBDB5}
input[type=checkbox]{width:16px;height:16px;vertical-align:middle}
td.num input{width:72px}td.num{text-align:right}
.num{text-align:right;color:#A7B4B1;width:34px}
input.code{width:80px}
.tools{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin:10px 0}
#q{width:260px}#count{color:#A7B4B1}
#replace-panel,#add-panel{display:none;margin:10px 0;padding:12px;border:1px solid #3F494E;border-radius:8px;background:#293034}
#text{width:100%;height:130px;font:12px monospace}
#photos .item{display:inline-flex;position:relative;margin:0 8px 8px 0}
.shot{padding:0;border:3px solid transparent;border-radius:9px;background:none;cursor:pointer;display:block}
.shot img{display:block;height:130px;min-width:90px;border-radius:6px}
.shot.off{border-color:#FF9AA5}.shot.off img{opacity:.22}
.shot.off::after{content:"Hidden";position:absolute;inset:0;display:grid;place-items:center;color:#FF9AA5;font-weight:800}
.x{position:absolute;top:-7px;right:-7px;width:22px;height:22px;border-radius:50%;border:0;background:#293034;
   color:#FF9AA5;font-weight:800;cursor:pointer;line-height:20px}
.pick{position:absolute;top:-7px;left:-7px;width:20px;height:20px;z-index:2;accent-color:#8CBDB5}
.item{cursor:grab}.item.dragging{opacity:.3}
#shelf{max-height:132px;overflow:auto;display:flex;flex-wrap:wrap;gap:5px;padding:8px;border:1px solid #3F494E;border-radius:8px}
.dst{border:1px solid #3F494E;border-radius:5px;padding:4px 7px;font-size:12px;color:#A7B4B1;white-space:nowrap}
.dst.hot,#photos section.hot{border-color:#8CBDB5;background:#335A54;color:#EDF2EF}
#photos section{border:1px solid transparent;border-top-color:#3F494E;border-radius:6px;padding:2px 6px 6px}
details{margin:14px 0}summary{cursor:pointer;color:#A7B4B1}
</style>"""

SCRIPT = r"""<script>
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const note = m => $("#status").textContent = m;
async function post(url, body) {
  const r = await fetch(url, {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(body)});
  const j = await r.json().catch(() => ({ok:false, error:"Bad reply"}));
  if (!r.ok || !j.ok) throw new Error(j.error || "Failed");
  note((j.synced === false ? "Saved here, the server did not get it · " : "") + (j.note || "Saved"));
  return j;
}
function activate(tab) {
  $$(".tab").forEach(x => x.classList.toggle("on", x.dataset.tab === tab));
  $$("main > section").forEach(s => s.hidden = s.id !== tab);
  sessionStorage.setItem("flightsAdminTab", tab);
}
$$(".tab").forEach(b => b.onclick = () => activate(b.dataset.tab));
activate(sessionStorage.getItem("flightsAdminTab") || "flights");
addEventListener("scroll", () => sessionStorage.setItem("flightsAdminScroll", String(scrollY)));
const savedY = +sessionStorage.getItem("flightsAdminScroll");
if (savedY) scrollTo(0, savedY);
function filter() {
  const q = $("#q").value.toLowerCase(), cls = $("#cls").value;
  let n = 0;
  $$("#grid tbody tr").forEach(tr => {
    const hit = (!cls || tr.querySelector("select[data-f=cabin]").value === cls) && tr.dataset.q.includes(q);
    tr.hidden = !hit; if (hit) n++;
  });
  $("#count").textContent = n + " of " + $$("#grid tbody tr").length;
  $$("#photos section").forEach(s => s.hidden = !!q && !s.textContent.toLowerCase().includes(q));
}
$("#q").oninput = filter; $("#cls").onchange = filter;
$("#grid").addEventListener("change", async e => {
  const el = e.target, tr = el.closest("tr");
  if (!tr || !el.dataset.f) return;
  try { await post("/flight", {i:+tr.dataset.i, field:el.dataset.f, value:el.type === "checkbox" ? el.checked : el.value}); }
  catch (err) { note(err.message); }
});
$("#grid").addEventListener("click", async e => {
  const b = e.target.closest(".del"); if (!b) return;
  if (!confirm("Delete this flight? Its photos stay on disk but move to the hidden list.")) return;
  try { await post("/flight/delete", {i:+b.dataset.i}); setTimeout(() => location.reload(), 900); } catch (err) { note(err.message); }
});
$("#add").onclick = () => $("#add-panel").style.display = $("#add-panel").style.display === "block" ? "none" : "block";
$("#add-go").onclick = async () => {
  const f = {date:$("#n-date").value, fn:$("#n-fn").value, o:$("#n-o").value, d:$("#n-d").value,
             cabin:$("#n-cabin").value, km:+$("#n-km").value, dur:+$("#n-dur").value, intl:$("#n-intl").checked};
  try { await post("/flight/add", {flight:f}); setTimeout(() => location.reload(), 900); } catch (err) { note(err.message); }
};
$("#replace").onclick = () => $("#replace-panel").style.display = $("#replace-panel").style.display === "block" ? "none" : "block";
$("#file").onchange = async e => { const f = e.target.files[0]; if (f) $("#text").value = await f.text(); };
$("#replace-go").onclick = async () => {
  if (!confirm("Replace the whole flight database? A backup is kept first.")) return;
  try { await post("/database", {json:$("#text").value}); setTimeout(() => location.reload(), 900); } catch (err) { note(err.message); }
};
$("#save-airlines").onclick = async () => {
  const m = {};
  $$("#airlines tr").forEach(tr => {
    const k = tr.querySelector(".code").value.trim(), v = tr.querySelector("[data-name]").value.trim();
    if (k && v) m[k] = v;
  });
  try { await post("/airlines", {map:m}); } catch (err) { note(err.message); }
};
$("#photos").addEventListener("click", async e => {
  const x = e.target.closest(".x");
  if (x) {
    if (!confirm("Delete this photo file as well? This cannot be undone.")) return;
    try { await post("/photo/delete", {f:x.dataset.f}); x.closest(".item").remove(); } catch (err) { note(err.message); }
    return;
  }
  const b = e.target.closest(".shot"); if (!b) return;
  const removed = !b.classList.contains("off");
  try {
    await post("/photo", {f:b.dataset.f, removed});
    b.classList.toggle("off", removed);
    const s = b.closest("section");
    s.querySelector("small").textContent = s.querySelectorAll(".shot:not(.off)").length + " on · " +
                                            s.querySelectorAll(".shot.off").length + " off";
  } catch (err) { note(err.message); }
});
let dragging = [];
$("#photos").addEventListener("dragstart", e => {
  const item = e.target.closest(".item"); if (!item) return;
  const name = item.dataset.f, checked = chosen();
  dragging = checked.includes(name) ? checked : [name];
  item.classList.add("dragging");
  e.dataTransfer.effectAllowed = "move";
  e.dataTransfer.setData("text/plain", name);
});
$("#photos").addEventListener("dragend", () => {
  dragging = [];
  $$(".dragging, .hot").forEach(x => x.classList.remove("dragging", "hot"));
});
$("#photos").addEventListener("dragover", e => {
  const dst = e.target.closest(".dst, section[data-i]"); if (!dst) return;
  e.preventDefault();
  $$(".hot").forEach(x => x.classList.remove("hot"));
  dst.classList.add("hot");
});
$("#photos").addEventListener("drop", e => {
  const dst = e.target.closest(".dst, section[data-i]"); if (!dst) return;
  e.preventDefault();
  const names = dragging.length ? dragging : [e.dataTransfer.getData("text/plain")].filter(Boolean);
  if (!names.length) return;
  note("Moving " + names.length + " photo(s)...");
  post("/photo/move", {names, to:+dst.dataset.i})
    .then(() => setTimeout(() => location.reload(), 900))
    .catch(err => note(err.message));
  dragging = [];
  $$(".hot, .dragging").forEach(x => x.classList.remove("hot", "dragging"));
});
function chosen() { return $$("#photos .pick:checked").map(x => x.dataset.f); }
$("#selall").onchange = e => $$("#photos section:not([hidden]) .pick").forEach(x => x.checked = e.target.checked);
$("#move-go").onclick = async () => {
  const names = chosen(), sel = $("#move-to");
  if (!names.length || !sel.value) return note("Tick some photos and pick a target flight");
  if (!confirm("Move " + names.length + " photo(s) to " + sel.selectedOptions[0].text + "?")) return;
  try { await post("/photo/move", {names, to:+sel.value}); setTimeout(() => location.reload(), 900); } catch (err) { note(err.message); }
};
$("#hide-sel").onclick = async () => {
  const names = chosen(); if (!names.length) return note("Tick some photos first");
  try { await post("/photo/set-many", {names, removed:true}); setTimeout(() => location.reload(), 900); } catch (err) { note(err.message); }
};
$("#show-add").onclick = () => $("#add-photos").style.display = $("#add-photos").style.display === "block" ? "none" : "block";
$("#add-photos-go").onclick = async () => {
  const files = [...$("#new-files").files], to = $("#new-flight").value, c = $("#new-kind").value;
  if (!files.length || !to) return note("Choose images and a flight first");
  const out = [];
  for (const f of files) {
    const data = await new Promise(r => { const rd = new FileReader(); rd.onload = () => r(rd.result); rd.readAsDataURL(f); });
    out.push({name:f.name, data:data.split(",")[1]});
  }
  note("Adding " + out.length + " photo(s)...");
  try { const j = await post("/photo/add", {files:out, i:+to, c}); note(j.note); setTimeout(() => location.reload(), 900); }
  catch (err) { note(err.message); }
};
</script>"""


def page():
    d = flights_file()
    flights, airports = d["flights"], d["airports"]
    airlines = airlines_file()
    idx, rm = photos_file("index.json"), photos_file("removed.json")
    on, off = Counter(p["i"] for p in idx), Counter(p["i"] for p in rm)
    city = lambda c: escape(airports.get(c, {}).get("city", c))
    search = lambda f: " ".join([f["date"], f["fn"], f["o"], f["d"], f["cabin"]] + [airports.get(c, {}).get("city", "") for c in (f["o"], f["d"])]).lower()
    codes = "".join(f'<option value="{escape(c)}"></option>' for c in sorted(airports))

    rows = []
    for i, f in enumerate(flights):
        opts = "".join(f'<option value="{c}"{" selected" if f.get("cabin") == c else ""}>{label(c)}</option>'
                       for c in CABINS)
        cell = lambda k, v: f'<input data-f="{k}" value="{escape(str(v))}">'
        rows.append(
            f'<tr data-i="{i}" data-q="{escape(search(f))}"><td class="num">{i}</td>'
            f'<td>{cell("date", f.get("date", ""))}</td>'
            f'<td>{cell("fn", f.get("fn", ""))}</td>'
            f'<td>{cell("o", f.get("o", ""))}</td>'
            f'<td>{cell("d", f.get("d", ""))}</td>'
            f'<td><select data-f="cabin">{opts}</select></td>'
            f'<td class="num">{cell("km", f.get("km", 0))}</td>'
            f'<td class="num">{cell("dur", f.get("dur", 0))}</td>'
            f'<td class="mid"><input type="checkbox" data-f="intl"{" checked" if f.get("intl") else ""}></td>'
            f'<td class="num">{on.get(i, 0)}</td>'
            f'<td><button class="del" title="Delete flight">×</button></td></tr>')

    arows = "".join(
        f'<tr><td><input class="code" data-code="{escape(k)}" value="{escape(k)}"></td>'
        f'<td><input data-name="{escape(k)}" value="{escape(v)}"></td></tr>'
        for k, v in sorted(airlines.items()))

    groups = {}
    for p in idx:
        groups.setdefault(p["i"], {"on": [], "off": []})["on"].append(p)
    for p in rm:
        groups.setdefault(p["i"], {"on": [], "off": []})["off"].append(p)
    gout = []
    for i in sorted(groups, reverse=True):
        f = flights[i] if 0 <= i < len(flights) else None
        head = (f'{f["date"]} · {escape(f["fn"])} · {city(f["o"])} → {city(f["d"])} · {label(f["cabin"])}'
                if f else "Unlinked photo, no matching flight")
        hidden = {p["f"] for p in groups[i]["off"]}
        shots = "".join(
            f'<div class="item" draggable="true" data-f="{escape(p["f"])}">'
            f'<input type="checkbox" class="pick" data-f="{escape(p["f"])}" title="Select">'
            f'<button class="shot{" off" if p["f"] in hidden else ""}" data-f="{escape(p["f"])}"'
            f' title="{escape(p["c"])}"><img loading="lazy" src="/photo/{escape(p["f"])}" alt=""></button>'
            f'<button class="x" data-f="{escape(p["f"])}" title="Delete file">×</button></div>'
            for p in sorted(groups[i]["on"] + groups[i]["off"], key=lambda p: p["f"]))
        gout.append(f'<section data-i="{i}"><h3>{head}<small>{len(groups[i]["on"])} on · {len(groups[i]["off"])} off</small></h3>'
                    f'<div>{shots}</div></section>')

    clsopts = "".join(f'<option value="{c}">{label(c)}</option>' for c in CABINS)
    ncls = "".join(f'<option value="{c}"{" selected" if c == "Business" else ""}>{label(c)}</option>' for c in CABINS)
    fopts = "".join(
        f'<option value="{i}">{f["date"]} · {escape(f["fn"])} · {city(f["o"])} → {city(f["d"])} · {label(f["cabin"])}</option>'
        for i, f in enumerate(flights))
    kopts = "".join(f'<option value="{k}">{k}</option>' for k in KINDS)
    shelf = "".join(
        f'<div class="dst" data-i="{i}">{f["date"]} · {escape(f["fn"])} · {city(f["o"])} → {city(f["d"])} · {label(f["cabin"])}</div>'
        for i, f in enumerate(flights))
    return f"""<!doctype html><meta charset="utf-8"><title>Flights admin</title>
{STYLE}
<header><b>Flights admin</b>
<button class="tab on" data-tab="flights">Flights</button><button class="tab" data-tab="photos">Photos</button>
<a class="act" href="/export" download="flights.json">Download flights.json</a>
<span id="status">{len(flights)} flights · {len(idx)} photos on the TV</span></header>
<main>
<section id="flights">
  <div class="tools"><input id="q" placeholder="Search date, flight, city, class">
    <select id="cls"><option value="">All classes</option>{clsopts}</select><span id="count">{len(flights)} of {len(flights)}</span>
    <button class="act" id="add">Add flight</button><button class="act" id="replace">Replace database</button></div>
  <div id="add-panel"><div class="tools">
    <input id="n-date" placeholder="2019-04-26" size="12"><input id="n-fn" placeholder="NW204" size="9">
    <input id="n-o" placeholder="CPH" list="codes" size="5"><input id="n-d" placeholder="LHR" list="codes" size="5">
    <select id="n-cabin">{ncls}</select><input id="n-km" placeholder="km" size="7"><input id="n-dur" placeholder="min" size="7">
    <label><input type="checkbox" id="n-intl" checked> international</label>
    <button class="act" id="add-go">Add</button></div></div>
  <div id="replace-panel">Paste a full flights.json, or choose a file. Photos are kept and re-pointed where possible.
    <div class="tools" style="margin-top:8px"><input type="file" id="file" accept=".json,application/json">
    <button class="act" id="replace-go">Replace</button></div><textarea id="text" spellcheck="false"></textarea></div>
  <div id="grid"><table><thead><tr><th>#</th><th>Date</th><th>Flight</th><th>From</th><th>To</th><th>Class</th>
    <th>km</th><th>min</th><th>Intl</th><th>Photos</th><th></th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>
  <datalist id="codes">{codes}</datalist>
  <details><summary>Airline names (the text on the departures board)</summary>
    <div class="tools"><button class="act" id="save-airlines">Save airlines</button></div>
    <table id="airlines"><tbody>{arows}</tbody></table></details>
</section>
<section id="photos" hidden>
  <div class="tools">Click a photo to hide it from the TV, click again to bring it back. × deletes the file.
    {len(idx)} showing · {len(rm)} hidden</div>
  <div class="tools"><label><input type="checkbox" id="selall"> select shown</label>
    <select id="move-to"><option value="">Move selected to flight…</option>{fopts}</select>
    <button class="act" id="move-go">Move</button><button class="act" id="hide-sel">Hide selected</button>
    <button class="act" id="show-add">Add photos</button></div>
  <div class="tools">Drag a photo onto another flight's group, or onto a chip here. Tick several to drag them together.</div>
  <div id="shelf">{shelf}</div>
  <div id="add-photos">Choose local images, then file them under a flight:
    <div class="tools" style="margin-top:8px"><input type="file" id="new-files" accept="image/*" multiple>
    <select id="new-flight">{fopts}</select><select id="new-kind">{kopts}</select>
    <button class="act" id="add-photos-go">Add</button></div></div>
  <div id="photo-groups">{''.join(gout)}</div>
</section>
</main>
{SCRIPT}"""


class Handler(BaseHTTPRequestHandler):
    def send(self, code, body, ctype="text/plain"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def local(self):
        return self.headers.get("Host", "").split(":")[0] in ("127.0.0.1", "localhost")

    def body(self):
        return json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))

    def do_GET(self):
        if not self.local():
            return self.send(403, b"")
        if self.path == "/":
            return self.send(200, page().encode(), "text/html; charset=utf-8")
        if self.path == "/export":
            return self.send(200, (DATA / "flights.json").read_bytes(), "application/json")
        name = Path(self.path).name
        if self.path.startswith("/photo/") and name.endswith(".jpg") and (PHOTOS / name).is_file():
            return self.send(200, (PHOTOS / name).read_bytes(), "image/jpeg")
        self.send(404, b"")

    def do_POST(self):
        # JSON only, so a form on another site cannot post here
        if not self.local() or self.headers.get("Content-Type") != "application/json":
            return self.send(403, b"")
        try:
            q = self.body()
            if self.path == "/flight":
                result = edit_flight(int(q["i"]), str(q["field"]), q["value"])
            elif self.path == "/flight/add":
                result = add_flight(q["flight"])
            elif self.path == "/flight/delete":
                result = delete_flight(int(q["i"]))
            elif self.path == "/database":
                result = replace_database(str(q["json"]))
            elif self.path == "/airlines":
                result = set_airlines(q["map"])
            elif self.path == "/photo":
                result = toggle_photo(str(q["f"]), bool(q["removed"]))
            elif self.path == "/photo/move":
                result = move_photos(q["names"], int(q["to"]))
            elif self.path == "/photo/set-many":
                result = set_many(q["names"], bool(q["removed"]))
            elif self.path == "/photo/add":
                result = add_photos(q["files"], int(q["i"]), str(q["c"]))
            elif self.path == "/photo/delete":
                result = delete_photo(str(q["f"]))
            else:
                result = {"ok": False, "error": "Unknown action"}
        except (ValueError, KeyError, TypeError, json.JSONDecodeError) as err:
            result = {"ok": False, "error": str(err)}
        self.send(200, json.dumps(result).encode(), "application/json")

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port", type=int, default=PORT)
    p.add_argument("--no-open", action="store_true")
    a = p.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    url = f"http://127.0.0.1:{a.port}/"
    if not a.no_open:
        webbrowser.open(url)
    print(f"Flights admin on {url}  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped")
