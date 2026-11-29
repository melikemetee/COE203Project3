"""Every SQL query of the project is in this file."""
import sqlite3
from datetime import date
from pathlib import Path

from models import Parcel, Pesticide, Planting, Spraying

SCHEMA_FILE = Path(__file__).with_name("schema.sql")

PLANTING_SELECT = """
    select p.id, p.parcel_id, pa.name, pa.area_decare, p.crop, p.season,
           p.planted_on, h.harvested_on, h.kg
    from plantings as p
    join parcels as pa on pa.id = p.parcel_id
    left join harvests as h on h.planting_id = p.id
"""


def connect(path):
    db = sqlite3.connect(path, autocommit=True)
    db.execute("pragma foreign_keys = on")
    return db


def planting_from_row(row):
    pid, laid, lname, area, crop, season, planted_on, harvested_on, kg = row
    return Planting(
        pid, laid, lname, area, crop, season,
        date.fromisoformat(planted_on),
        date.fromisoformat(harvested_on) if harvested_on is not None else None,
        kg,
    )


class SqlFarmRepository:
    def __init__(self, db):
        self.db = db

    def create_schema(self):
        self.db.executescript(SCHEMA_FILE.read_text(encoding="utf-8"))

    def add_parcel(self, name, area_decare):
        cur = self.db.execute("insert into parcels(name, area_decare) values(?, ?)", (name, area_decare))
        return cur.lastrowid

    def add_pesticide(self, name, interval_days):
        cur = self.db.execute("insert into pesticides(name, harvest_interval_days) values(?, ?)", (name, interval_days))
        return cur.lastrowid

    def add_planting(self, parcel_id, crop, planted_on):
        cur = self.db.execute(
            "insert into plantings(parcel_id, crop, season, planted_on) values(?, ?, ?, ?)",
            (parcel_id, crop, planted_on.year, planted_on.isoformat()),
        )
        return cur.lastrowid

    def add_spraying(self, planting_id, pesticide_id, sprayed_on):
        cur = self.db.execute(
            "insert into sprayings(planting_id, pesticide_id, sprayed_on) values(?, ?, ?)",
            (planting_id, pesticide_id, sprayed_on.isoformat()),
        )
        return cur.lastrowid

    def add_harvest(self, planting_id, harvested_on, kg):
        cur = self.db.execute(
            "insert into harvests(planting_id, harvested_on, kg) values(?, ?, ?)",
            (planting_id, harvested_on.isoformat(), kg),
        )
        return cur.lastrowid

    def update_harvest_kg(self, planting_id, kg):
        return self.db.execute("update harvests set kg = ? where planting_id = ?", (kg, planting_id)).rowcount

    def delete_harvest(self, planting_id):
        return self.db.execute("delete from harvests where planting_id = ?", (planting_id,)).rowcount

    def get_planting(self, planting_id):
        row = self.db.execute(PLANTING_SELECT + " where p.id = ?", (planting_id,)).fetchone()
        return planting_from_row(row) if row is not None else None

    def open_plantings(self):
        rows = self.db.execute(PLANTING_SELECT + " where h.id is null order by p.id")
        return [planting_from_row(row) for row in rows]

    def plantings_on_parcel(self, parcel_id):
        rows = self.db.execute(PLANTING_SELECT + " where p.parcel_id = ? order by p.planted_on, p.id", (parcel_id,))
        return [planting_from_row(row) for row in rows]

    def sprayings_for(self, planting_id):
        rows = self.db.execute(
            """
            select s.planting_id, pe.name, s.sprayed_on, pe.harvest_interval_days
            from sprayings as s
            join pesticides as pe on pe.id = s.pesticide_id
            where s.planting_id = ?
            order by s.sprayed_on, s.id
            """,
            (planting_id,),
        )
        return [Spraying(pid, name, date.fromisoformat(day), days) for pid, name, day, days in rows]

    def previous_yield_on_parcel(self, planting):
        row = self.db.execute(
            """
            select h.kg / p_area.area_decare
            from harvests as h
            join plantings as p on p.id = h.planting_id
            join parcels as p_area on p_area.id = p.parcel_id
            where p.parcel_id = ? and p.crop = ? and p.planted_on < ?
            order by p.planted_on desc, p.id desc
            limit 1
            """,
            (planting.parcel_id, planting.crop, planting.planted_on.isoformat()),
        ).fetchone()
        return row[0] if row is not None else None

    def crop_average_yield(self, planting):
        row = self.db.execute(
            """
            select avg(h.kg / pa.area_decare)
            from harvests as h
            join plantings as p on p.id = h.planting_id
            join parcels as pa on pa.id = p.parcel_id
            where p.crop = ? and p.id <> ?
            """,
            (planting.crop, planting.id),
        ).fetchone()
        return row[0]

    def parcel_by_name(self, name):
        row = self.db.execute("select id, name, area_decare from parcels where name = ?", (name,)).fetchone()
        return Parcel(*row) if row is not None else None

    def list_parcels(self):
        return [Parcel(*row) for row in self.db.execute("select id, name, area_decare from parcels order by name")]

    def pesticide_by_name(self, name):
        row = self.db.execute("select id, name, harvest_interval_days from pesticides where name = ?", (name,)).fetchone()
        return Pesticide(*row) if row is not None else None

    def list_pesticides(self):
        return [Pesticide(*row) for row in self.db.execute("select id, name, harvest_interval_days from pesticides order by name")]