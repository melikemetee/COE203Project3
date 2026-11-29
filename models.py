from dataclasses import dataclass
from datetime import date, timedelta


@dataclass(frozen=True)
class Parcel:
    id: int
    name: str
    area_decare: float


@dataclass(frozen=True)
class Planting:
    id: int
    parcel_id: int
    parcel_name: str
    area_decare: float
    crop: str
    season: int
    planted_on: date
    harvested_on: date | None = None
    harvest_kg: float | None = None

    @property
    def is_harvested(self):
        return self.harvested_on is not None

    @property
    def yield_per_decare(self):
        if self.harvest_kg is None:
            return None
        return self.harvest_kg / self.area_decare


@dataclass(frozen=True)
class Pesticide:
    id: int
    name: str
    harvest_interval_days: int


@dataclass(frozen=True)
class Spraying:
    planting_id: int
    pesticide: str
    sprayed_on: date
    interval_days: int

    @property
    def safe_from(self):
        return self.sprayed_on + timedelta(days=self.interval_days)