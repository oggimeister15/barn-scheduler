# scheduler.py
from typing import List, Dict, Optional, Tuple
from database import (
    get_all_staff,
    get_availability_for_month,
    save_schedule,
    load_schedule_for_month,
)
from models import Staff, Availability, get_days_in_month
import inspect

# ============================================================
# LOAD STAFF MODELS
# ============================================================

def load_staff_models() -> List[Staff]:
    rows = get_all_staff()
    return [Staff.from_row(r) for r in rows]


# ============================================================
# FIXED SCHEDULE RULE
# ============================================================

def staff_matches_fixed_rule(staff: Staff, date_str: str, shift: str) -> bool:
    """
    Fixed schedule = guaranteed placement IF:
    - staff.fixed_schedule == True
    - weekday flag for that date is True
    - shift respects morning_only / afternoon_only
    """
    if not staff.active:
        return False

    if not staff.fixed_schedule:
        return False

    from datetime import datetime
    d = datetime.fromisoformat(date_str)
    dow = d.strftime("%A").lower()

    if not getattr(staff, dow, False):
        return False

    if shift == "morning" and staff.afternoon_only:
        return False

    if shift == "afternoon" and staff.morning_only:
        return False

    return True


# ============================================================
# AVAILABILITY MAP
# ============================================================

def _build_availability_map(year: int, month: int) -> Dict[Tuple[int, str], Availability]:
    raw = get_availability_for_month(year, month)
    amap: Dict[Tuple[int, str], Availability] = {}

    for sid, d, code, essential_day in raw:
        amap[(int(sid), d)] = Availability(
            staff_id=int(sid),
            date=d,
            code=code,
            essential_day=bool(essential_day),
        )

    return amap


# ============================================================
# MAIN SCHEDULER
# ============================================================

def _eligible_for_shift(staff: Staff, date_str: str, shift: str,
                        availability: Optional[Availability]) -> bool:
    """Return whether a staff member can work this date/shift."""
    if not staff.active:
        return False

    if availability is not None:
        if availability.is_hard_unavailable(shift):
            return False
        required = availability.required_shift()
        if required not in (None, "any", shift):
            return False
    else:
        # When no date-specific code exists, the employee's weekday
        # availability is the source of truth.
        from datetime import datetime
        weekday = datetime.fromisoformat(date_str).strftime("%A").lower()
        if not getattr(staff, weekday, False):
            return False

    if shift == "morning" and staff.afternoon_only:
        return False
    if shift == "afternoon" and staff.morning_only:
        return False
    return True


def _staff_priority(staff: Staff, date_str: str, shift: str,
                    availability: Optional[Availability],
                    monthly_opportunities: Dict[int, int],
                    monthly_assignments: Dict[int, int]) -> float:
    """Priority score: honor commitments, scarce availability, then balance load."""
    score = 0.0
    if availability and availability.essential_day:
        score += 100000
    if staff.essential_month:
        score += 50000
    if staff_matches_fixed_rule(staff, date_str, shift):
        score += 20000

    if availability:
        code = (availability.code or "").upper()
        if code == "AA":
            score += 3000
        score += availability.preference_score(shift) * 10
    else:
        score += 10
        if shift == "morning" and staff.fixed_morning:
            score += 20
        if shift == "afternoon" and staff.fixed_afternoon:
            score += 20

    if staff.position == 0:
        score += 2
    elif staff.position == 1:
        score += 1
    # Retain the application's existing fallback preference order.
    if staff.id == 9:
        score += 3
    elif staff.id == 2:
        score += 2

    # A person with only a handful of eligible opportunities should not
    # lose out to someone available nearly every day. Reduce repeat loading
    # over the month without allowing fairness to override hard constraints.
    opportunities = max(1, monthly_opportunities.get(staff.id, 1))
    score += 40.0 / opportunities
    score -= 2.0 * monthly_assignments.get(staff.id, 0)
    return score


def _allocate_day(date_str: str, staff_list: List[Staff],
                  availability_map: Dict[Tuple[int, str], Availability],
                  morning_slots: int, afternoon_slots: int,
                  monthly_opportunities: Dict[int, int],
                  monthly_assignments: Dict[int, int],
                  existing_morning: Optional[List[Optional[int]]] = None,
                  existing_afternoon: Optional[List[Optional[int]]] = None):
    """Fill daily shift slots with maximum distinct coverage before doubles."""
    morning = list(existing_morning or [None] * morning_slots)
    afternoon = list(existing_afternoon or [None] * afternoon_slots)
    morning = (morning + [None] * morning_slots)[:morning_slots]
    afternoon = (afternoon + [None] * afternoon_slots)[:afternoon_slots]

    # Preserve manual assignments; they count as already used for the day.
    assigned_to_shift = {}
    for shift, values in (("morning", morning), ("afternoon", afternoon)):
        for idx, staff_id in enumerate(values):
            if staff_id is not None:
                assigned_to_shift.setdefault(staff_id, (shift, idx))

    slots = []
    for shift, values in (("morning", morning), ("afternoon", afternoon)):
        for idx, staff_id in enumerate(values):
            if staff_id is None:
                slots.append((shift, idx))

    candidates_by_slot = {}
    staff_by_id = {s.id: s for s in staff_list}
    for slot in slots:
        shift, _ = slot
        eligible = []
        for staff in staff_list:
            if staff.id in assigned_to_shift:
                continue
            av = availability_map.get((staff.id, date_str))
            if _eligible_for_shift(staff, date_str, shift, av):
                priority = _staff_priority(staff, date_str, shift, av,
                                            monthly_opportunities, monthly_assignments)
                eligible.append((priority, staff.id))
        eligible.sort(key=lambda item: (-item[0], item[1]))
        candidates_by_slot[slot] = eligible

    # Maximum-cardinality bipartite matching. Slots with the fewest eligible
    # people are attempted first, preventing flexible staff from consuming
    # the only candidate for a restricted shift.
    slot_match = {}
    staff_match = {}

    def place(slot, seen_staff):
        for _, staff_id in candidates_by_slot[slot]:
            if staff_id in seen_staff:
                continue
            seen_staff.add(staff_id)
            previous_slot = staff_match.get(staff_id)
            if previous_slot is None or place(previous_slot, seen_staff):
                staff_match[staff_id] = slot
                slot_match[slot] = staff_id
                return True
        return False

    ordered_slots = sorted(
        slots,
        key=lambda slot: (len(candidates_by_slot[slot]),
                          0 if slot[0] == "morning" else 1, slot[1]),
    )
    for slot in ordered_slots:
        place(slot, set())

    for slot, staff_id in slot_match.items():
        shift, idx = slot
        (morning if shift == "morning" else afternoon)[idx] = staff_id
        assigned_to_shift[staff_id] = slot

    # Only after all possible distinct assignments have been made, allow a
    # person already working the opposite shift to cover a remaining slot.
    # Never duplicate someone within the same shift.
    for shift, values, other_values in (
        ("morning", morning, afternoon),
        ("afternoon", afternoon, morning),
    ):
        for idx, current in enumerate(values):
            if current is not None:
                continue
            doubles = []
            for staff_id in set(other_values):
                if staff_id is None or staff_id in values:
                    continue
                staff = staff_by_id.get(staff_id)
                if not staff:
                    continue
                av = availability_map.get((staff_id, date_str))
                if _eligible_for_shift(staff, date_str, shift, av):
                    priority = _staff_priority(staff, date_str, shift, av,
                                               monthly_opportunities, monthly_assignments)
                    doubles.append((priority, staff_id))
            if doubles:
                doubles.sort(key=lambda item: (-item[0], item[1]))
                values[idx] = doubles[0][1]

    # Count each occupied shift slot so a double contributes twice to the
    # monthly workload and is less likely to become a repeated default.
    for staff_id in morning + afternoon:
        if staff_id is not None:
            monthly_assignments[staff_id] = monthly_assignments.get(staff_id, 0) + 1

    return morning, afternoon


def generate_month_schedule(
    year: int,
    month: int,
    seasonal_third_slot: bool = False,
    use_three_morning: Optional[bool] = None,
    use_three_afternoon: Optional[bool] = None,
):
    """Generate the month, maximizing eligible coverage and limiting doubles."""
    morning_slots = 3 if (seasonal_third_slot if use_three_morning is None else bool(use_three_morning)) else 2
    afternoon_slots = 3 if (seasonal_third_slot if use_three_afternoon is None else bool(use_three_afternoon)) else 2

    staff_list = load_staff_models()
    availability_map = _build_availability_map(year, month)
    days = get_days_in_month(year, month)
    monthly_assignments = {s.id: 0 for s in staff_list}
    monthly_opportunities = {s.id: 0 for s in staff_list}

    for date_str in days:
        for staff in staff_list:
            av = availability_map.get((staff.id, date_str))
            for shift in ("morning", "afternoon"):
                if _eligible_for_shift(staff, date_str, shift, av):
                    monthly_opportunities[staff.id] += 1

    warnings: List[str] = []
    for date_str in days:
        morning, afternoon = _allocate_day(
            date_str, staff_list, availability_map,
            morning_slots, afternoon_slots,
            monthly_opportunities, monthly_assignments,
        )
        # database.save_schedule's positional order is M1, M2, A1, A2, M3, A3.
        m = morning + [None] * (3 - len(morning))
        a = afternoon + [None] * (3 - len(afternoon))
        try:
            save_schedule(date_str, m[0], m[1], a[0], a[1], m[2], a[2])
        except Exception as exc:
            warnings.append(f"Could not save schedule for {date_str}: {exc}")

    try:
        return load_schedule_for_month(year, month), warnings
    except Exception:
        return [], warnings


# ============================================================
# FILL OPENINGS FOR MANUAL PAGE
# ============================================================

def fill_openings(existing_assignments, year, month):
    """Fill blank manual slots, preserving existing selections and using doubles only as a last resort."""
    staff_list = load_staff_models()
    availability_map = _build_availability_map(year, month)
    days = get_days_in_month(year, month)
    monthly_assignments = {s.id: 0 for s in staff_list}
    monthly_opportunities = {s.id: 0 for s in staff_list}

    for date_str in days:
        for staff in staff_list:
            av = availability_map.get((staff.id, date_str))
            for shift in ("morning", "afternoon"):
                if _eligible_for_shift(staff, date_str, shift, av):
                    monthly_opportunities[staff.id] += 1

    filled = {}
    for date_str, shifts in existing_assignments.items():
        morning = list(shifts.get("morning", []))
        afternoon = list(shifts.get("afternoon", []))
        # Preserve the number of slots represented by the manual page.
        morning_slots = len(morning)
        afternoon_slots = len(afternoon)
        morning, afternoon = _allocate_day(
            date_str, staff_list, availability_map,
            morning_slots, afternoon_slots,
            monthly_opportunities, monthly_assignments,
            existing_morning=morning,
            existing_afternoon=afternoon,
        )
        filled[date_str] = {"morning": morning, "afternoon": afternoon}
    return filled

