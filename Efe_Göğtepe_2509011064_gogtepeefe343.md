# Efe Göptepe - 2509011064

GitHub: gogtepeefe343

## What I worked on

In this project I was responsible for the database schema, the model classes and the business rules. These are the files `schema.sql`, `models.py` and `rules.py`.

## schema.sql

I created the five tables of the database: parcels, pesticides, plantings, sprayings and harvests. All tables are STRICT, so SQLite checks the column types. The tables are connected with foreign keys. For example, a planting belongs to a parcel, and a spraying belongs to a planting and a pesticide.

I also added CHECK constraints so wrong data can't be saved. The parcel area and the harvest weight must be greater than 0, the harvest interval can't be negative, and dates must be in YYYY-MM-DD format. Parcel and pesticide names are unique. planting_id is unique in the harvests table, so a planting can only be harvested once.

## models.py

I wrote the dataclasses Parcel, Planting, Pesticide and Spraying. They are frozen, so they can't be changed after they are created. Planting has is_harvested and yield_per_decare (kg divided by the area). Spraying has safe_from, which is the spraying date plus the harvest interval of the pesticide.

## rules.py

This file has the two main rules of the project.

harvest_decision checks if a planting can be harvested on a given date. It refuses the harvest if the planting doesn't exist, if it is already harvested or if the date is before the planting date. If no pesticide was sprayed, the harvest is allowed. Otherwise it looks at all sprayings and uses the one with the latest safe date. If that date hasn't come yet, it returns a message with the pesticide name and the number of days left.

yield_check calculates the yield per decare and compares it with a reference. The reference is the previous harvest of the same crop on the same parcel. If there isn't one, it uses the farm average for that crop. If there is no earlier harvest at all, the new harvest becomes the baseline. If the yield drops by 30% or more, alert is true.

I also added the FarmReadRepository protocol. The rules only need four read methods from it, so they don't depend on SQL and can be tested without the database or the CLI.
