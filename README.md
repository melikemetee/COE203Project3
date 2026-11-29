# COE203Project3

A Python and SQLite application for tracking farm parcels, crop plantings, pesticide sprayings, and harvests through both a command-line interface (`farm.py`) and a local web interface (`web.py`). It enforces pre-harvest pesticide waiting intervals and checks for significant yield drops (`30%+`) with actionable follow-up guidance.

## Project Structure

* `farm.py` — CLI argument parser, demo seeding, and command handlers (`init`, `seed`, `add-parcel`, `add-pesticide`, `plant`, `spray`, `harvest`, `fix-harvest`, `undo-harvest`, `status`, `history`)
* `web.py` — Lightweight local HTTP web interface (`http://127.0.0.1:8000`) for planting, spraying, recording harvests, and viewing status/history
* `models.py` — Frozen dataclasses representing domain entities (`Parcel`, `Planting`, `Pesticide`, `Spraying`)
* `rules.py` — Business rules for harvest safety intervals and yield comparison/alerts (`harvest_decision`, `yield_check`, `FarmReadRepository`)
* `repository.py` — SQLite connection setup, schema creation, and parameterized queries (`SqlFarmRepository`)
* `schema.sql` — SQLite `STRICT` table definitions, foreign keys, uniqueness constraints, and `CHECK` constraints
* `contributions/` — Individual team member contribution files (`FULL_NAME_STUDENTID_githubusername.md`)
* `README.md` — Project documentation and usage guide

## CLI Commands

* `init` — Creates the database tables from `schema.sql`
* `seed` — Initializes tables and populates demo parcels, pesticides, plantings, sprayings, and harvests
* `add-parcel <name> <area>` — Adds a parcel with area in decares (`> 0`)
* `add-pesticide <name> <days>` — Adds a pesticide and its harvest waiting period in days (`>= 0`)
* `plant <parcel> <crop> [--date YYYY-MM-DD]` — Starts a new planting on a parcel that has no unharvested crop
* `spray <planting_id> <pesticide> [--date YYYY-MM-DD]` — Records a pesticide spraying on an active planting and prints the earliest safe harvest date
* `harvest <planting_id> <kg> [--date YYYY-MM-DD]` — Records a harvest if waiting intervals allow it, then reports yield per decare and any yield-drop alert
* `fix-harvest <planting_id> <kg>` — Updates the recorded weight (`kg`) of an existing harvest
* `undo-harvest <planting_id>` — Removes a saved harvest so the planting becomes open again
* `status [--date YYYY-MM-DD]` — Lists unharvested plantings and whether they are ready or waiting on a pesticide interval
* `history <parcel>` — Shows all plantings, sprayings, and harvest results on a parcel

## Web Interface (`web.py`)

Run `python web.py demo.db` (defaults to `demo.db` on port `8000`) and open `http://127.0.0.1:8000` in a browser. If the target database has no parcels yet, `web.py` creates the schema and seeds the demo dataset automatically.

Through the web interface, users can:

* **Plant Crop (`/plant`):** Select an existing parcel, enter a crop name, and choose a planting date.
* **Spray Pesticide (`/spray`):** Pick an unharvested planting, select a pesticide, and record a spraying date.
* **Record Harvest (`/harvest`):** Pick an unharvested planting, enter harvest weight (`kg`) and date, and see harvest blocks or yield-drop alerts.
* **Review Tables:** View unharvested plantings with readiness/waiting status alongside full season history.

## Core Rules

* **Harvest waiting interval:** Blocks harvesting before `sprayed_on + harvest_interval_days` for any pesticide applied to the planting.
* **Yield drop alert (`30%+`):** Computes `kg / area_decare` and compares against the previous harvest of the same crop on that parcel (or the farm average for that crop if none exists on the parcel). If yield drops by `30%` or more, it prints an `ALERT` with guidance to check field conditions or use `fix-harvest` / `history`.

## Demo Flow (Windows PowerShell)

```powershell
Remove-Item demo.db -ErrorAction SilentlyContinue
python farm.py --db demo.db seed
python farm.py --db demo.db history north
python farm.py --db demo.db harvest 3 13000 --date 2026-11-23
python farm.py --db demo.db harvest 3 13000 --date 2026-11-25
python farm.py --db demo.db history north
python farm.py --db demo.db status --date 2026-11-25