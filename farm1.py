import argparse
import math
import sqlite3
import sys
from datetime import date
from pathlib import Path

from repository import SqlFarmRepository, connect
from rules import harvest_decision, yield_check

DEMO_PARCELS = [("north", 20.0), ("south", 15.0), ("river", 10.0)]
DEMO_PESTICIDES = [("insecticide-a", 7), ("fungicide-b", 14), ("herbicide-c", 30)]
DEMO_PLANTINGS = [
    ("north", "corn", "2025-04-18", [("fungicide-b", "2025-10-10")], ("2025-11-05", 19000)),
    ("south", "sugar-beet", "2025-03-20", [("insecticide-a", "2025-09-15")], ("2025-11-10", 90000)),
    ("north", "corn", "2026-04-20", [("herbicide-c", "2026-05-20"), ("fungicide-b", "2026-11-10"), ("insecticide-a", "2026-11-15")], None),
    ("south", "sugar-beet", "2026-03-25", [("insecticide-a", "2026-10-01")], None),
    ("river", "corn", "2026-05-05", [], None),
]


class FarmError(ValueError):
    pass


def clean(text):
    name = text.strip().lower()
    if not name:
        raise FarmError("a name must not be empty")
    return name


def iso_date(text):
    try:
        return date.fromisoformat(text)
    except ValueError as err:
        raise argparse.ArgumentTypeError(f"{text!r} is not a YYYY-MM-DD date") from err


def positive_num(text):
    val = float(text)
    if not math.isfinite(val) or val <= 0:
        raise argparse.ArgumentTypeError("must be a finite number greater than 0")
    return val


def non_neg_int(text):
    val = int(text)
    if val < 0:
        raise argparse.ArgumentTypeError("must be 0 or more")
    return val


def get_parcel(repo, name):
    parcel = repo.parcel_by_name(clean(name))
    if parcel is None:
        names = ", ".join(p.name for p in repo.list_parcels()) or "none yet"
        raise FarmError(f"no parcel named {name!r}. Parcels: {names}")
    return parcel


def get_planting(repo, pid):
    planting = repo.get_planting(pid)
    if planting is None:
        raise FarmError(f"no planting with ID {pid}. Run 'status' to see the IDs.")
    return planting


def show_yield(planting, res):
    if res.reference is None:
        print(f"Yield: {res.per_decare:,.1f} kg/decare. First {planting.crop} harvest on the farm, saved as the baseline.")
        return
    print(f"Yield: {res.per_decare:,.1f} kg/decare. Reference ({res.basis}): {res.reference:,.1f} kg/decare. Change: {res.change:+.1%}.")
    if res.alert:
        print(f"ALERT: {planting.crop} on {planting.parcel_name} yielded {-res.change:.1%} less than the {res.basis}. Check irrigation, pests and soil on {planting.parcel_name} before planting {planting.crop} there again.")
        print(f"Next step: run 'fix-harvest {planting.id} <kg>' if the weight was entered wrong, or 'history {planting.parcel_name}' to review past seasons.")


def seed_demo_data(repo):
    pids = {name: repo.add_parcel(name, area) for name, area in DEMO_PARCELS}
    pest_ids = {name: repo.add_pesticide(name, days) for name, days in DEMO_PESTICIDES}
    for parcel, crop, planted_on, sprays, harvest in DEMO_PLANTINGS:
        planting_id = repo.add_planting(pids[parcel], crop, date.fromisoformat(planted_on))
        for pest, sprayed_on in sprays:
            repo.add_spraying(planting_id, pest_ids[pest], date.fromisoformat(sprayed_on))
        if harvest is not None:
            harvested_on, kg = harvest
            repo.add_harvest(planting_id, date.fromisoformat(harvested_on), kg)


def cmd_init(repo, args):
    repo.create_schema()
    print(f"Tables are ready in {args.db}.")
    return 0


def cmd_seed(repo, args):
    repo.create_schema()
    try:
        seed_demo_data(repo)
    except sqlite3.IntegrityError as err:
        raise FarmError(f"{args.db} already has data. Seed a new, empty database file.") from err
    print(f"Added demo data to {args.db}: {len(DEMO_PARCELS)} parcels, {len(DEMO_PESTICIDES)} pesticides, {len(DEMO_PLANTINGS)} plantings.")
    return 0


def cmd_add_parcel(repo, args):
    name = clean(args.name)
    try:
        pid = repo.add_parcel(name, args.area)
    except sqlite3.IntegrityError as err:
        raise FarmError(f"a parcel named {name!r} already exists") from err
    print(f"Added parcel {name} ({args.area:g} decares), ID {pid}.")
    return 0


def cmd_add_pesticide(repo, args):
    name = clean(args.name)
    try:
        repo.add_pesticide(name, args.days)
    except sqlite3.IntegrityError as err:
        raise FarmError(f"a pesticide named {name!r} already exists") from err
    print(f"Added pesticide {name} with a {args.days}-day harvest interval.")
    return 0


def cmd_plant(repo, args):
    day = args.date or date.today()
    parcel = get_parcel(repo, args.parcel)
    crop = clean(args.crop)
    busy = next((p for p in repo.plantings_on_parcel(parcel.id) if not p.is_harvested), None)
    if busy:
        raise FarmError(f"{parcel.name} still has unharvested {busy.crop} (planting {busy.id}). Harvest it first.")
    pid = repo.add_planting(parcel.id, crop, day)
    print(f"Planted {crop} on {parcel.name} on {day} (planting ID {pid}).")
    return 0