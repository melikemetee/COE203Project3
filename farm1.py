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


def cmd_spray(repo, args):
    day = args.date or date.today()
    planting = get_planting(repo, args.planting_id)
    if planting.is_harvested:
        raise FarmError(f"planting {planting.id} was harvested on {planting.harvested_on}; it cannot be sprayed now.")
    if day < planting.planted_on:
        raise FarmError(f"{day} is before the planting date {planting.planted_on}.")
    pest = repo.pesticide_by_name(clean(args.pesticide))
    if pest is None:
        names = ", ".join(p.name for p in repo.list_pesticides()) or "none yet"
        raise FarmError(f"no pesticide named {args.pesticide!r}. Pesticides: {names}")
    repo.add_spraying(planting.id, pest.id, day)
    dec = harvest_decision(repo, planting.id, day)
    print(f"Recorded {pest.name} on {planting.crop} at {planting.parcel_name} on {day} ({pest.harvest_interval_days}-day harvest interval).")
    print(f"Earliest safe harvest for planting {planting.id}: {dec.safe_from} (set by {dec.pesticide}).")
    return 0


def cmd_harvest(repo, args):
    day = args.date or date.today()
    planting = get_planting(repo, args.planting_id)
    dec = harvest_decision(repo, planting.id, day)
    if not dec.allowed:
        print(f"HARVEST BLOCKED: {dec.reason}")
        return 1
    repo.add_harvest(planting.id, day, args.kg)
    print(f"Saved harvest: {args.kg:,.0f} kg of {planting.crop} from {planting.parcel_name} on {day}.")
    show_yield(planting, yield_check(repo, planting, args.kg))
    return 0


def cmd_fix_harvest(repo, args):
    planting = get_planting(repo, args.planting_id)
    if not planting.is_harvested:
        raise FarmError(f"planting {planting.id} has no harvest to fix yet.")
    repo.update_harvest_kg(planting.id, args.kg)
    print(f"Changed the harvest of {planting.crop} on {planting.parcel_name} from {planting.harvest_kg:,.0f} kg to {args.kg:,.0f} kg.")
    show_yield(planting, yield_check(repo, planting, args.kg))
    return 0


def cmd_undo_harvest(repo, args):
    planting = get_planting(repo, args.planting_id)
    if repo.delete_harvest(planting.id) == 0:
        raise FarmError(f"planting {planting.id} has no harvest to undo.")
    print(f"Deleted the harvest of {planting.crop} on {planting.parcel_name}. Planting {planting.id} is open again.")
    return 0


def cmd_status(repo, args):
    day = args.date or date.today()
    plantings = repo.open_plantings()
    if not plantings:
        print("No unharvested plantings.")
        return 0
    print(f"Unharvested plantings on {day}:\n{'ID':>3}  {'Parcel':<8} {'Crop':<11} {'Planted':<11} Harvest")
    for p in plantings:
        dec = harvest_decision(repo, p.id, day)
        if dec.allowed:
            state = "ready"
        elif dec.safe_from is not None:
            state = f"wait until {dec.safe_from} ({(dec.safe_from - day).days} d, {dec.pesticide})"
        else:
            state = "not planted yet on this date"
        print(f"{p.id:>3}  {p.parcel_name:<8} {p.crop:<11} {p.planted_on!s:<11} {state}")
    return 0


def cmd_history(repo, args):
    parcel = get_parcel(repo, args.parcel)
    print(f"{parcel.name}: {parcel.area_decare:g} decares")
    plantings = repo.plantings_on_parcel(parcel.id)
    if not plantings:
        print("  no plantings yet")
    for p in plantings:
        outcome = (
            f"harvested {p.harvested_on}, {p.harvest_kg:,.0f} kg = {p.yield_per_decare:,.1f} kg/decare"
            if p.is_harvested else "not harvested yet"
        )
        print(f"  [{p.id}] {p.season} {p.crop}: planted {p.planted_on}, {outcome}")
        for s in repo.sprayings_for(p.id):
            print(f"        sprayed {s.pesticide} on {s.sprayed_on}, safe from {s.safe_from}")
    return 0


def build_parser():
    parser = argparse.ArgumentParser(description="Track plantings, pesticide sprayings and harvests on a farm.")
    parser.add_argument("--db", default="farm.db", help="SQLite database file (default: farm.db)")
    subs = parser.add_subparsers(dest="command", required=True)

    specs = [
        ("init", "create the tables", cmd_init, [], False),
        ("seed", "fill a new database with demo data", cmd_seed, [], False),
        ("add-parcel", "add a parcel of land", cmd_add_parcel, [("name", {}), ("area", {"type": positive_num})], False),
        ("add-pesticide", "add a pesticide and its harvest interval", cmd_add_pesticide, [("name", {}), ("days", {"type": non_neg_int})], False),
        ("plant", "start a planting on a parcel", cmd_plant, [("parcel", {}), ("crop", {})], True),
        ("spray", "record a pesticide application", cmd_spray, [("planting_id", {"type": int}), ("pesticide", {})], True),
        ("harvest", "harvest a planting if the rules allow it", cmd_harvest, [("planting_id", {"type": int}), ("kg", {"type": positive_num})], True),
        ("fix-harvest", "correct the kg of a saved harvest", cmd_fix_harvest, [("planting_id", {"type": int}), ("kg", {"type": positive_num})], False),
        ("undo-harvest", "delete a harvest that was saved by mistake", cmd_undo_harvest, [("planting_id", {"type": int})], False),
        ("status", "show which plantings can be harvested", cmd_status, [], True),
        ("history", "show every season on one parcel", cmd_history, [("parcel", {})], False),
    ]
    for name, help_text, handler, pos_args, has_date in specs:
        sub = subs.add_parser(name, help=help_text)
        sub.set_defaults(handler=handler)
        for arg_name, kw in pos_args:
            sub.add_argument(arg_name, **kw)
        if has_date:
            sub.add_argument("--date", type=iso_date, default=None)
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.command not in ("init", "seed") and not Path(args.db).exists():
        print(f"Error: {args.db} does not exist. Run 'init' or 'seed' first.", file=sys.stderr)
        return 1
    db = connect(args.db)
    try:
        return args.handler(SqlFarmRepository(db), args)
    except FarmError as err:
        print(f"Error: {err}", file=sys.stderr)
        return 1
    except sqlite3.OperationalError as err:
        print(f"Database error: {err}. Did you run 'init' for {args.db}?", file=sys.stderr)
        return 1
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())