from datetime import date
from http.server import BaseHTTPRequestHandler, HTTPServer
import html
import sqlite3
import sys
from urllib.parse import parse_qs

from farm import seed_demo_data
from repository import SqlFarmRepository, connect
from rules import harvest_decision, yield_check

DB_PATH = sys.argv[1] if len(sys.argv) > 1 else "demo.db"
PORT = 8000


def ensure_ready(repo, db):
    repo.create_schema()
    if not repo.list_parcels():
        with db:
            seed_demo_data(repo)


def field_val(form, key, default=""):
    return form.get(key, [default])[0].strip()


def date_val(form, key="date"):
    raw = field_val(form, key, str(date.today()))
    return date.fromisoformat(raw or str(date.today()))


def render_page(msg="", alert=False):
    db = connect(DB_PATH)
    repo = SqlFarmRepository(db)
    try:
        ensure_ready(repo, db)
        today = date.today()
        parcels = repo.list_parcels()
        pesticides = repo.list_pesticides()
        open_list = repo.open_plantings()

        p_opts = "".join(
            f"<option value='{html.escape(p.name)}'>{html.escape(p.name)} ({p.area_decare:g} da)</option>"
            for p in parcels
        )
        s_opts = "".join(
            f"<option value='{html.escape(pe.name)}'>{html.escape(pe.name)} ({pe.harvest_interval_days}d)</option>"
            for pe in pesticides
        )
        o_opts = "".join(
            f"<option value='{p.id}'>#{p.id} — {html.escape(p.parcel_name)} / {html.escape(p.crop)}</option>"
            for p in open_list
        )

        open_rows = "".join(
            f"<tr><td>#{p.id}</td><td>{html.escape(p.parcel_name)}</td><td>{html.escape(p.crop)}</td>"
            f"<td>{p.planted_on}</td><td>{html.escape('Ready' if harvest_decision(repo, p.id, today).allowed else f'Wait until {harvest_decision(repo, p.id, today).safe_from} ({harvest_decision(repo, p.id, today).pesticide})')}</td></tr>"
            for p in open_list
        ) or "<tr><td colspan='5'>No unharvested plantings.</td></tr>"

        hist_rows = "".join(
            f"<tr><td>#{p.id}</td><td>{html.escape(parcel.name)}</td><td>{html.escape(p.crop)}</td><td>{p.planted_on}</td>"
            f"<td>{html.escape(f'{p.harvested_on} — {p.harvest_kg:,.0f} kg ({p.yield_per_decare:,.1f} kg/da)' if p.is_harvested else 'Active')}</td></tr>"
            for parcel in parcels
            for p in repo.plantings_on_parcel(parcel.id)
        ) or "<tr><td colspan='5'>No records yet.</td></tr>"

        bg, border = ("#fdecea", "#e53935") if alert else ("#e8f5e9", "#43a047")
        banner = (
            f"<div style='padding:10px;margin-bottom:16px;background:{bg};border-left:4px solid {border};'>{html.escape(msg)}</div>"
            if msg else ""
        )

        return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Field Tracker</title>
<style>
body{{font-family:Arial,sans-serif;max-width:880px;margin:28px auto;padding:0 15px;color:#222}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:14px;margin-bottom:22px}}
.card{{border:1px solid #ddd;border-radius:6px;padding:12px;background:#fafafa}}
form{{display:flex;flex-direction:column;gap:8px}}
input,select,button{{padding:7px 10px;font-size:14px}}
table{{width:100%;border-collapse:collapse;margin-bottom:22px}}
th,td{{border:1px solid #ccc;padding:8px;text-align:left}} th{{background:#f4f4f4}}
</style></head><body>
<h1>Field Tracker ({html.escape(DB_PATH)})</h1>{banner}
<div class="grid">
  <div class="card"><h3>1. Plant Crop</h3><form method="post" action="/plant">
    <select name="parcel" required>{p_opts}</select>
    <input type="text" name="crop" placeholder="Crop (e.g. corn, sugar-beet)" required>
    <input type="date" name="date" value="{today}"><button type="submit">Plant</button>
  </form></div>
  <div class="card"><h3>2. Spray Pesticide</h3><form method="post" action="/spray">
    <select name="planting_id" required>{o_opts}</select>
    <select name="pesticide" required>{s_opts}</select>
    <input type="date" name="date" value="{today}"><button type="submit">Spray</button>
  </form></div>
  <div class="card"><h3>3. Record Harvest</h3><form method="post" action="/harvest">
    <select name="planting_id" required>{o_opts}</select>
    <input type="number" step="0.1" name="kg" placeholder="Weight (kg)" required>
    <input type="date" name="date" value="{today}"><button type="submit">Harvest</button>
  </form></div>
</div>
<h2>Unharvested Plantings</h2>
<table><tr><th>ID</th><th>Parcel</th><th>Crop</th><th>Planted</th><th>Status</th></tr>{open_rows}</table>
<h2>All Seasons History</h2>
<table><tr><th>ID</th><th>Parcel</th><th>Crop</th><th>Planted</th><th>Outcome</th></tr>{hist_rows}</table>
</body></html>"""
    finally:
        db.close()


class FarmHandler(BaseHTTPRequestHandler):
    def send_html(self, content):
        data = content.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self.send_html(render_page())

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode("utf-8")
        form = parse_qs(body)
        db = connect(DB_PATH)
        repo = SqlFarmRepository(db)
        try:
            ensure_ready(repo, db)
            if self.path == "/plant":
                parcel = repo.parcel_by_name(field_val(form, "parcel").lower())
                crop = field_val(form, "crop").lower()
                day = date_val(form)
                if parcel is None or not crop:
                    return self.send_html(render_page("Select a valid parcel and crop name.", True))
                busy = next((p for p in repo.plantings_on_parcel(parcel.id) if not p.is_harvested), None)
                if busy:
                    return self.send_html(render_page(f"{parcel.name} already has unharvested {busy.crop}.", True))
                pid = repo.add_planting(parcel.id, crop, day)
                return self.send_html(render_page(f"Planted {crop} on {parcel.name} (#{pid})."))

            if self.path == "/spray":
                pid = int(field_val(form, "planting_id", "0"))
                pes = repo.pesticide_by_name(field_val(form, "pesticide").lower())
                day = date_val(form)
                planting = repo.get_planting(pid)
                if planting is None or pes is None:
                    return self.send_html(render_page("Invalid planting or pesticide selection.", True))
                if planting.is_harvested or day < planting.planted_on:
                    return self.send_html(render_page("Cannot spray harvested planting or before planting date.", True))
                repo.add_spraying(pid, pes.id, day)
                dec = harvest_decision(repo, pid, day)
                return self.send_html(render_page(f"Sprayed {pes.name} on #{pid}. Safe from {dec.safe_from}."))

            if self.path == "/harvest":
                pid = int(field_val(form, "planting_id", "0"))
                kg = float(field_val(form, "kg", "0"))
                day = date_val(form)
                planting = repo.get_planting(pid)
                if kg <= 0 or planting is None:
                    return self.send_html(render_page("Invalid weight or planting selection.", True))
                dec = harvest_decision(repo, pid, day)
                if not dec.allowed:
                    return self.send_html(render_page(f"HARVEST BLOCKED: {dec.reason}", True))
                repo.add_harvest(pid, day, kg)
                y = yield_check(repo, planting, kg)
                msg = (
                    f"Saved {kg:,.0f} kg of {planting.crop}. ALERT: Yield dropped {-y.change:.1%} vs {y.basis}!"
                    if y.alert else f"Saved harvest: {kg:,.0f} kg of {planting.crop} ({y.per_decare:,.1f} kg/da)."
                )
                return self.send_html(render_page(msg, y.alert))

            self.send_error(404)
        except (ValueError, sqlite3.IntegrityError) as err:
            self.send_html(render_page(f"Error: {err}", True))
        finally:
            db.close()

    def log_message(self, format, *args):
        pass


if __name__ == "__main__":
    print(f"Running on http://127.0.0.1:{PORT} using {DB_PATH}")
    HTTPServer(("127.0.0.1", PORT), FarmHandler).serve_forever()