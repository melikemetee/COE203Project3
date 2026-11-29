from dataclasses import dataclass
from datetime import date
from typing import Protocol

YIELD_DROP_LIMIT = 0.30


class FarmReadRepository(Protocol):
    def get_planting(self, planting_id: int): ...
    def sprayings_for(self, planting_id: int): ...
    def previous_yield_on_parcel(self, planting): ...
    def crop_average_yield(self, planting): ...


def plural(count, word):
    if count == 1:
        return f"{count} {word}"
    return f"{count} {word}s"


@dataclass(frozen=True)
class HarvestDecision:
    allowed: bool
    reason: str
    safe_from: date | None = None
    pesticide: str | None = None


def harvest_decision(repo: FarmReadRepository, planting_id: int, today: date):
    planting = repo.get_planting(planting_id)
    if planting is None:
        return HarvestDecision(False, f"no planting with ID {planting_id}. Run 'status' to see the IDs.")

    where = f"{planting.crop} on {planting.parcel_name}"
    if planting.is_harvested:
        return HarvestDecision(False, f"{where} was already harvested on {planting.harvested_on}.")
    if today < planting.planted_on:
        return HarvestDecision(False, f"{today} is before {where} was planted ({planting.planted_on}).")

    sprayings = repo.sprayings_for(planting_id)
    if not sprayings:
        return HarvestDecision(True, f"{where} has no pesticide on record.")

    limiting = max(sprayings, key=lambda s: s.safe_from)
    if today < limiting.safe_from:
        days_left = (limiting.safe_from - today).days
        reason = (
            f"{where} cannot be harvested on {today}. "
            f"{limiting.pesticide} was sprayed on {limiting.sprayed_on} "
            f"and needs {plural(limiting.interval_days, 'day')}. "
            f"Earliest safe harvest: {limiting.safe_from} ({plural(days_left, 'day')} left)."
        )
        return HarvestDecision(False, reason, limiting.safe_from, limiting.pesticide)

    reason = f"all harvest intervals for {where} ended by {limiting.safe_from}."
    return HarvestDecision(True, reason, limiting.safe_from, limiting.pesticide)


@dataclass(frozen=True)
class YieldResult:
    per_decare: float
    reference: float | None
    basis: str

    @property
    def change(self):
        if self.reference is None:
            return None
        return (self.per_decare - self.reference) / self.reference

    @property
    def alert(self):
        return self.change is not None and self.change <= -YIELD_DROP_LIMIT


def yield_check(repo: FarmReadRepository, planting, kg: float):
    per_decare = kg / planting.area_decare

    reference = repo.previous_yield_on_parcel(planting)
    if reference is not None:
        return YieldResult(per_decare, reference, f"previous {planting.crop} harvest on {planting.parcel_name}")

    reference = repo.crop_average_yield(planting)
    if reference is not None:
        return YieldResult(per_decare, reference, f"farm average for {planting.crop}")

    return YieldResult(per_decare, None, "no earlier harvest")