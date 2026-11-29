create table if not exists parcels(
    id          integer primary key,
    name        text not null unique,
    area_decare real not null check(area_decare > 0)
) strict;

create table if not exists pesticides(
    id                    integer primary key,
    name                  text not null unique,
    harvest_interval_days integer not null check(harvest_interval_days >= 0)
) strict;

create table if not exists plantings(
    id         integer primary key,
    parcel_id  integer not null,
    crop       text not null,
    season     integer not null,
    planted_on text not null check(date(planted_on) = planted_on),
    foreign key(parcel_id) references parcels(id)
) strict;

create table if not exists sprayings(
    id           integer primary key,
    planting_id  integer not null,
    pesticide_id integer not null,
    sprayed_on   text not null check(date(sprayed_on) = sprayed_on),
    foreign key(planting_id) references plantings(id),
    foreign key(pesticide_id) references pesticides(id)
) strict;

create table if not exists harvests(
    id           integer primary key,
    planting_id  integer not null unique,
    harvested_on text not null check(date(harvested_on) = harvested_on),
    kg           real not null check(kg > 0),
    foreign key(planting_id) references plantings(id)
) strict;