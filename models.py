# models.py
from dataclasses import dataclass
from datetime import date, timedelta
import calendar
from typing import List, Optional


# ============================================================
# STAFF MODEL
# ============================================================

@dataclass
class Staff:
    id: int
    name: str

    fixed_weekdays: bool
    fixed_weekends: bool
    fixed_morning: bool
    fixed_afternoon: bool

    active: bool

    monday: bool = False
    tuesday: bool = False
    wednesday: bool = False
    thursday: bool = False
    friday: bool = False
    saturday: bool = False
    sunday: bool = False

    fixed_schedule: bool = False
    position: int = 2  # 0 = Manager, 1 = Assistant, 2 = Staff

    essential_month: bool = False  # Essential for entire month

    # ------------------------------------------------------------
    # Derived properties
    # ------------------------------------------------------------

    @property
    def morning_only(self) -> bool:
        return self.fixed_morning and not self.fixed_afternoon

    @property
    def afternoon_only(self) -> bool:
        return self.fixed_afternoon and not self.fixed_morning

    def is_weekday_only(self) -> bool:
        return self.fixed_weekdays and not self.fixed_weekends

    def is_weekend_only(self) -> bool:
        return self.fixed_weekends and not self.fixed_weekdays

    def is_essential(self) -> bool:
        return bool(self.essential_month)

    @classmethod
    def from_row(cls, row):
        """
        Convert DB row into Staff object.
        Supports both tuple rows and dict rows.
        """
        if isinstance(row, dict):
            return cls(
                id=int(row.get("id")),
                name=row.get("name"),
                fixed_weekdays=bool(row.get("fixed_weekdays", False)),
                fixed_weekends=bool(row.get("fixed_weekends", False)),
                fixed_morning=bool(row.get("fixed_morning", False)),
                fixed_afternoon=bool(row.get("fixed_afternoon", False)),
                active=bool(row.get("active", True)),
                monday=bool(row.get("monday", False)),
                tuesday=bool(row.get("tuesday", False)),
                wednesday=bool(row.get("wednesday", False)),
                thursday=bool(row.get("thursday", False)),
                friday=bool(row.get("friday", False)),
                saturday=bool(row.get("saturday", False)),
                sunday=bool(row.get("sunday", False)),
                fixed_schedule=bool(row.get("fixed_schedule", False)),
                position=int(row.get("position", 2)),
                essential_month=bool(row.get("essential_month", False)),
            )

        # Tuple row fallback
        vals = list(row)
        while len(vals) < 17:
            vals.append(None)

        return cls(
            id=int(vals[0]),
            name=vals[1],
            fixed_weekdays=bool(vals[2]),
            fixed_weekends=bool(vals[3]),
            fixed_morning=bool(vals[4]),
            fixed_afternoon=bool(vals[5]),
            active=bool(vals[6]),
            monday=bool(vals[7]),
            tuesday=bool(vals[8]),
            wednesday=bool(vals[9]),
            thursday=bool(vals[10]),
            friday=bool(vals[11]),
            saturday=bool(vals[12]),
            sunday=bool(vals[13]),
            fixed_schedule=bool(vals[14]),
            position=int(vals[15]),
            essential_month=bool(vals[16]),
        )


# ============================================================
# AVAILABILITY MODEL
# ============================================================

@dataclass
class Availability:
    staff_id: int
    date: str  # "YYYY-MM-DD"
    code: str  # UM/UE/UA/OFF/AM/AE/AA
    essential_day: bool = False

    # ------------------------------------------------------------
    # HARD CONSTRAINTS
    # ------------------------------------------------------------

    def is_hard_unavailable(self, shift: str) -> bool:
        c = (self.code or "").upper()

        if c in ("UA", "OFF"):
            return True
        if c == "UM" and shift == "morning":
            return True
        if c == "UE" and shift == "afternoon":
            return True

        return False

    # ------------------------------------------------------------
    # REQUIRED SHIFT
    # ------------------------------------------------------------

    def required_shift(self) -> Optional[str]:
        c = (self.code or "").upper()

        if c in ("UA", "OFF"):
            return None
        if c == "UM":
            return "afternoon"
        if c == "UE":
            return "morning"
        if c == "AM":
            return "morning"
        if c == "AE":
            return "afternoon"
        if c == "AA":
            return "any"

        return None

    # ------------------------------------------------------------
    # SOFT PREFERENCE SCORE
    # ------------------------------------------------------------

    def preference_score(self, shift: str) -> int:
        c = (self.code or "").upper()

        if c == "AA":
            return 2
        if c == "AM":
            return 4 if shift == "morning" else 1
        if c == "AE":
            return 4 if shift == "afternoon" else 1
        if c == "UM":
            return -5 if shift == "morning" else 1
        if c == "UE":
            return -5 if shift == "afternoon" else 1
        if c in ("UA", "OFF"):
            return -10

        return 0


# ============================================================
# CALENDAR HELPERS
# ============================================================

def get_days_in_month(year: int, month: int) -> List[str]:
    first = date(year, month, 1)
    _, ndays = calendar.monthrange(year, month)
    return [(first + timedelta(days=i)).isoformat() for i in range(ndays)]