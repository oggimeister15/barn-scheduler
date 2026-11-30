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

def generate_month_schedule(
    year: int,
    month: int,
    seasonal_third_slot: bool = False,
    use_three_morning: Optional[bool] = None,
    use_three_afternoon: Optional[bool] = None,
):
    """
    Full barn-accurate scheduler with:
    - essential_day override
    - essential_month
    - UM/UE/UA/OFF hard constraints
    - AM/AE soft preferences
    - AA hard-available priority rules
    - fixed schedule
    - weekday flags
    - manager/assistant fallback
    - double-shift last resort
    """

    morning_three = seasonal_third_slot if use_three_morning is None else bool(use_three_morning)
    afternoon_three = seasonal_third_slot if use_three_afternoon is None else bool(use_three_afternoon)

    morning_slots = 3 if morning_three else 2
    afternoon_slots = 3 if afternoon_three else 2

    staff_list = load_staff_models()
    availability_map = _build_availability_map(year, month)
    days = get_days_in_month(year, month)

    schedule_rows = []
    warnings: List[str] = []

    # ------------------------------------------------------------
    # SCORING MODEL
    # ------------------------------------------------------------

    def base_score_for_staff(s: Staff, date: str, shift: str, av: Optional[Availability]) -> int:
        """
        Combine:
        - availability preference
        - position (manager > assistant > staff)
        - Erica/Amy fallback priority
        """
        score = 0

        # Soft preference score
        if av:
            score += av.preference_score(shift)
        else:
            # No availability record → derive from weekday flags
            from datetime import datetime
            dow_name = datetime.fromisoformat(date).strftime("%A").lower()
            if getattr(s, dow_name, False):
                score += 2
            if shift == "morning" and s.fixed_morning:
                score += 2
            if shift == "afternoon" and s.fixed_afternoon:
                score += 2

        # Position bonus
        if s.position == 0:  # Manager
            score += 2
        elif s.position == 1:  # Assistant
            score += 1

        # Erica (id=9) primary fallback
        if s.id == 9:
            score += 3
        # Amy (id=2) secondary fallback
        elif s.id == 2:
            score += 2

        return score

    # ------------------------------------------------------------
    # CHOOSE CANDIDATES FOR A SHIFT
    # ------------------------------------------------------------

    def choose_candidates(
        candidates: List[Staff],
        date: str,
        shift: str,
        already_assigned: set,
        slots: int,
    ) -> List[int]:
        """
        Select staff for a shift based on:
        - essential_day
        - essential_month
        - required_shift
        - hard constraints
        - soft preferences
        - AA priority rules
        """
        avail_candidates = []

        for s in candidates:
            if not s.active:
                continue

            av = availability_map.get((s.id, date))

            # Hard unavailable
            if av and av.is_hard_unavailable(shift):
                continue

            # Required shift (essential overrides)
            if av and av.required_shift() is not None:
                req = av.required_shift()
                if req == "any":
                    pass
                elif req != shift:
                    continue

            # Essential-day override
            if av and av.essential_day:
                # Essential-day staff MUST be used
                avail_candidates.append((9999, s))
                continue

            # Essential-month
            if s.essential_month:
                # Essential-month staff get high priority
                avail_candidates.append((5000, s))
                continue

            # AA priority rules
            if av and av.code.upper() == "AA":
                # Hard available, but lower than essential
                avail_candidates.append((3000, s))
                continue

            # Soft preference scoring
            score = base_score_for_staff(s, date, shift, av)
            avail_candidates.append((score, s))

        # Sort by score descending
        avail_candidates.sort(key=lambda x: (-x[0], x[1].id))

        chosen = []
        for score, s in avail_candidates:
            if len(chosen) >= slots:
                break
            if s.id in already_assigned:
                continue
            chosen.append(s.id)

        return chosen

    # ------------------------------------------------------------
    # DOUBLE-SHIFT FALLBACK (last resort)
    # ------------------------------------------------------------

    def fill_allow_reuse(current_list: List[int], date: str, shift: str, slots_left: int) -> List[int]:
        if slots_left <= 0:
            return []

        reuse_candidates = [s for s in staff_list if s.active]

        avail_candidates = []
        for s in reuse_candidates:
            av = availability_map.get((s.id, date))

            # Hard unavailable
            if av and av.is_hard_unavailable(shift):
                continue

            # Required shift
            if av and av.required_shift() is not None:
                req = av.required_shift()
                if req != "any" and req != shift:
                    continue

            # Essential-day staff cannot be reused
            if av and av.essential_day:
                continue

            # Essential-month staff cannot be reused
            if s.essential_month:
                continue

            score = base_score_for_staff(s, date, shift, av)
            avail_candidates.append((score, s))

        avail_candidates.sort(key=lambda x: (-x[0], x[1].id))

        chosen_ids = []
        for score, s in avail_candidates:
            if len(chosen_ids) >= slots_left:
                break
            if s.id in current_list:
                continue
            chosen_ids.append(s.id)

        return chosen_ids

    # ------------------------------------------------------------
    # MAIN LOOP — PER DAY
    # ------------------------------------------------------------

    for date in days:
        assigned_ids = set()
        m_assigned: List[int] = []
        a_assigned: List[int] = []

        # ------------------------------------------------------------
        # 1) Essential-day staff first
        # ------------------------------------------------------------
        for s in staff_list:
            av = availability_map.get((s.id, date))
            if av and av.essential_day:
                req = av.required_shift()
                if req == "morning":
                    if len(m_assigned) < morning_slots:
                        m_assigned.append(s.id)
                        assigned_ids.add(s.id)
                elif req == "afternoon":
                    if len(a_assigned) < afternoon_slots:
                        a_assigned.append(s.id)
                        assigned_ids.add(s.id)
                elif req == "any":
                    # Place in morning first
                    if len(m_assigned) < morning_slots:
                        m_assigned.append(s.id)
                        assigned_ids.add(s.id)
                    elif len(a_assigned) < afternoon_slots:
                        a_assigned.append(s.id)
                        assigned_ids.add(s.id)

        # ------------------------------------------------------------
        # 2) Essential-month staff next
        # ------------------------------------------------------------
        for s in staff_list:
            if s.id in assigned_ids:
                continue
            if not s.essential_month:
                continue

            av = availability_map.get((s.id, date))

            # If we have an availability row, use its required_shift logic
            if av:
                req = av.required_shift()

                # UA/OFF → truly unavailable, even if essential
                if av.code.upper() in ("UA", "OFF"):
                    continue

                if req == "morning":
                    if len(m_assigned) < morning_slots:
                        m_assigned.append(s.id)
                        assigned_ids.add(s.id)
                    continue
                elif req == "afternoon":
                    if len(a_assigned) < afternoon_slots:
                        a_assigned.append(s.id)
                        assigned_ids.add(s.id)
                    continue
                elif req == "any":
                    if len(m_assigned) < morning_slots:
                        m_assigned.append(s.id)
                        assigned_ids.add(s.id)
                    elif len(a_assigned) < afternoon_slots:
                        a_assigned.append(s.id)
                        assigned_ids.add(s.id)
                    continue

            # If no availability row, treat as "any" based on weekday flags
            from datetime import datetime
            d = datetime.fromisoformat(date)
            dow_name = d.strftime("%A").lower()

            # Only place them if their weekday flag says they can work
            if not getattr(s, dow_name, False):
                continue

            # Respect fixed_morning/fixed_afternoon if set
            if s.morning_only:
                if len(m_assigned) < morning_slots:
                    m_assigned.append(s.id)
                    assigned_ids.add(s.id)
                continue
            if s.afternoon_only:
                if len(a_assigned) < afternoon_slots:
                    a_assigned.append(s.id)
                    assigned_ids.add(s.id)
                continue

            # Otherwise, place in morning first, then afternoon
            if len(m_assigned) < morning_slots:
                m_assigned.append(s.id)
                assigned_ids.add(s.id)
            elif len(a_assigned) < afternoon_slots:
                a_assigned.append(s.id)
                assigned_ids.add(s.id)

        # ------------------------------------------------------------
        # 3) Fixed schedule staff
        # ------------------------------------------------------------
        for shift_name, assigned_list, slots in [
            ("morning", m_assigned, morning_slots),
            ("afternoon", a_assigned, afternoon_slots),
        ]:
            for s in staff_list:
                if s.id in assigned_ids:
                    continue
                if staff_matches_fixed_rule(s, date, shift_name):
                    if len(assigned_list) < slots:
                        assigned_list.append(s.id)
                        assigned_ids.add(s.id)

        # ------------------------------------------------------------
        # 4) Fill remaining morning slots
        # ------------------------------------------------------------
        if len(m_assigned) < morning_slots:
            remaining = [s for s in staff_list if s.id not in assigned_ids]
            chosen = choose_candidates(
                remaining,
                date,
                "morning",
                assigned_ids,
                morning_slots - len(m_assigned),
            )
            for sid in chosen:
                m_assigned.append(sid)
                assigned_ids.add(sid)

        # ------------------------------------------------------------
        # 5) Fill remaining afternoon slots
        # ------------------------------------------------------------
        if len(a_assigned) < afternoon_slots:
            remaining = [s for s in staff_list if s.id not in assigned_ids]
            chosen = choose_candidates(
                remaining,
                date,
                "afternoon",
                assigned_ids,
                afternoon_slots - len(a_assigned),
            )
            for sid in chosen:
                a_assigned.append(sid)
                assigned_ids.add(sid)

        # ------------------------------------------------------------
        # 6) Double-shift fallback (last resort)
        # ------------------------------------------------------------
        if len(m_assigned) < morning_slots:
            extra = fill_allow_reuse(m_assigned, date, "morning", morning_slots - len(m_assigned))
            for sid in extra:
                m_assigned.append(sid)

        if len(a_assigned) < afternoon_slots:
            extra = fill_allow_reuse(a_assigned, date, "afternoon", afternoon_slots - len(a_assigned))
            for sid in extra:
                a_assigned.append(sid)

        # ------------------------------------------------------------
        # 7) Save schedule
        # ------------------------------------------------------------
        try:
            sig = inspect.signature(save_schedule)
            params = sig.parameters
            if len(params) >= 7:
                m_slots = m_assigned + [None] * max(0, 3 - len(m_assigned))
                a_slots = a_assigned + [None] * max(0, 3 - len(a_assigned))
                save_schedule(date, *(m_slots[0:3] + a_slots[0:3]))
            else:
                save_schedule(date, m_assigned, a_assigned)
        except Exception:
            warnings.append(f"Could not save schedule for {date}")

        schedule_rows.append({"date": date, "morning": m_assigned, "afternoon": a_assigned})

    # ------------------------------------------------------------
    # Return final schedule
    # ------------------------------------------------------------

    try:
        persisted = load_schedule_for_month(year, month)
        return persisted, warnings
    except Exception:
        return schedule_rows, warnings


# ============================================================
# FILL OPENINGS FOR MANUAL PAGE
# ============================================================

def fill_openings(existing_assignments, year, month):
    """
    existing_assignments = {
        "2026-07-14": {
            "morning": [id1, id2, None],
            "afternoon": [id1, None, None]
        }
    }

    Only fill empty slots using availability rules.
    Manual selections are preserved.
    """

    # Load staff + availability
    staff_list = load_staff_models()
    availability_map = _build_availability_map(year, month)

    # Build a quick lookup: staff_id -> Staff object
    staff_by_id = {s.id: s for s in staff_list}

    # Helper: choose candidates using same logic as full scheduler
    def choose_candidates_local(date_str, shift, already_assigned, slots_needed):
        candidates = []

        for s in staff_list:
            if not s.active:
                continue
            if s.id in already_assigned:
                continue

            av = availability_map.get((s.id, date_str))

            # Hard unavailable
            if av and av.is_hard_unavailable(shift):
                continue

            # Required shift (essential overrides)
            if av and av.required_shift() is not None:
                req = av.required_shift()
                if req != "any" and req != shift:
                    continue

            # Essential-day override
            if av and av.essential_day:
                candidates.append((9999, s))
                continue

            # Essential-month
            if s.essential_month:
                candidates.append((5000, s))
                continue

            # AA priority
            if av and av.code.upper() == "AA":
                candidates.append((3000, s))
                continue

            # Soft preference scoring
            score = 0
            if av:
                score += av.preference_score(shift)
            else:
                # No availability row → use weekday flags
                from datetime import datetime
                dow = datetime.fromisoformat(date_str).strftime("%A").lower()
                if getattr(s, dow, False):
                    score += 2
                if shift == "morning" and s.fixed_morning:
                    score += 2
                if shift == "afternoon" and s.fixed_afternoon:
                    score += 2

            # Position bonus
            if s.position == 0:  # Manager
                score += 2
            elif s.position == 1:  # Assistant
                score += 1

            # Erica fallback
            if s.id == 9:
                score += 3
            # Amy fallback
            elif s.id == 2:
                score += 2

            candidates.append((score, s))

        # Sort by score descending
        candidates.sort(key=lambda x: (-x[0], x[1].id))

        chosen = []
        for score, s in candidates:
            if len(chosen) >= slots_needed:
                break
            chosen.append(s.id)

        return chosen

    # Double-shift fallback (last resort)
    def fallback_reuse(date_str, shift, already_assigned, slots_needed):
        reuse_candidates = []

        for s in staff_list:
            if not s.active:
                continue

            av = availability_map.get((s.id, date_str))

            # Hard unavailable
            if av and av.is_hard_unavailable(shift):
                continue

            # Required shift
            if av and av.required_shift() is not None:
                req = av.required_shift()
                if req != "any" and req != shift:
                    continue

            # Essential-day cannot be reused
            if av and av.essential_day:
                continue

            # Essential-month cannot be reused
            if s.essential_month:
                continue

            # Score
            score = 0
            if av:
                score += av.preference_score(shift)
            else:
                from datetime import datetime
                dow = datetime.fromisoformat(date_str).strftime("%A").lower()
                if getattr(s, dow, False):
                    score += 2

            if s.position == 0:
                score += 2
            elif s.position == 1:
                score += 1

            if s.id == 9:
                score += 3
            elif s.id == 2:
                score += 2

            reuse_candidates.append((score, s))

        reuse_candidates.sort(key=lambda x: (-x[0], x[1].id))

        chosen = []
        for score, s in reuse_candidates:
            if len(chosen) >= slots_needed:
                break
            if s.id in already_assigned:
                continue
            chosen.append(s.id)

        return chosen

    # ------------------------------------------------------------
    # MAIN LOOP — fill only empty slots
    # ------------------------------------------------------------
    filled = {}

    for date_str, shifts in existing_assignments.items():
        morning = shifts["morning"][:]  # copy
        afternoon = shifts["afternoon"][:]

        assigned_ids = set([sid for sid in morning + afternoon if sid is not None])

        # Determine how many slots exist (2 or 3)
        morning_slots = len(morning)
        afternoon_slots = len(afternoon)

        # ------------------------------------------------------------
        # Fill morning
        # ------------------------------------------------------------
        empty_morning = [i for i, sid in enumerate(morning) if sid is None]
        if empty_morning:
            needed = len(empty_morning)
            chosen = choose_candidates_local(date_str, "morning", assigned_ids, needed)

            # If not enough candidates, fallback reuse
            if len(chosen) < needed:
                extra = fallback_reuse(date_str, "morning", assigned_ids, needed - len(chosen))
                chosen.extend(extra)

            # Fill the empty slots
            for idx, sid in zip(empty_morning, chosen):
                morning[idx] = sid
                assigned_ids.add(sid)

        # ------------------------------------------------------------
        # Fill afternoon
        # ------------------------------------------------------------
        empty_afternoon = [i for i, sid in enumerate(afternoon) if sid is None]
        if empty_afternoon:
            needed = len(empty_afternoon)
            chosen = choose_candidates_local(date_str, "afternoon", assigned_ids, needed)

            if len(chosen) < needed:
                extra = fallback_reuse(date_str, "afternoon", assigned_ids, needed - len(chosen))
                chosen.extend(extra)

            for idx, sid in zip(empty_afternoon, chosen):
                afternoon[idx] = sid
                assigned_ids.add(sid)

        filled[date_str] = {
            "morning": morning,
            "afternoon": afternoon,
        }

    return filled