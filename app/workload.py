"""Weekly timetable -> workload numbers and one plain-language insight linking workload to mood. Not a diagnosis."""
import re

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
FULL = {"Mon": "Monday", "Tue": "Tuesday", "Wed": "Wednesday", "Thu": "Thursday", "Fri": "Friday", "Sat": "Saturday"}
SCORE = {"calm": 5, "okay": 4, "tired": 3, "stressed": 2, "overwhelmed": 1}


def clean_timetable(d: dict) -> dict:
    """Validate {"periods": n, "minutes": m, "days": {"Mon": [0/1 x n], ...}}; 1 = teaching, 0 = free."""
    try:
        periods, minutes = int(d["periods"]), int(d.get("minutes", 40))
        if not (1 <= periods <= 12 and 20 <= minutes <= 90):
            raise ValueError
        days = {}
        for day in DAYS:
            row = list(d.get("days", {}).get(day, []))[:periods]
            days[day] = [1 if v else 0 for v in row] + [0] * (periods - len(row))
        start = str(d.get("start", "08:00"))
        lunch_after, lunch_minutes = int(d.get("lunch_after", 0)), int(d.get("lunch_minutes", 30))
        if not re.match(r"^([01]\d|2[0-3]):[0-5]\d$", start) or not (0 <= lunch_after < periods and 0 <= lunch_minutes <= 90):
            raise ValueError
        return {"periods": periods, "minutes": minutes, "days": days, "start": start,
                "lunch_after": lunch_after, "lunch_minutes": lunch_minutes}
    except (KeyError, TypeError, ValueError):
        raise ValueError("Timetable needs 1-12 periods of 20-90 minutes, a start time, and a lunch break inside the day.")


def summary(tt: dict, moods: list[tuple[str, int]]) -> dict:
    """tt: cleaned timetable. moods: (mood, weekday 0=Mon) for real check-ins in recent weeks."""
    per_day = {d: sum(tt["days"][d]) for d in DAYS}
    teaching = sum(per_day.values())
    hours = round(teaching * tt["minutes"] / 60, 1)
    school_days = [d for d in DAYS if per_day[d]]
    heaviest = max(school_days, key=lambda d: per_day[d]) if school_days else None
    no_break = [d for d in school_days if per_day[d] == tt["periods"]]
    avg = teaching / len(school_days) if school_days else 0
    heavy = {d for d in school_days if per_day[d] > avg}

    by_group = {"heavy": [], "light": []}
    for mood, wd in moods:
        if wd < 6 and DAYS[wd] in school_days:
            by_group["heavy" if DAYS[wd] in heavy else "light"].append(SCORE[mood])
    mean = lambda xs: round(sum(xs) / len(xs), 1)
    linked = len(by_group["heavy"]) >= 3 and len(by_group["light"]) >= 3

    if not teaching:
        insight = "Mark the periods you teach and I'll show your weekly workload here."
    elif linked and mean(by_group["heavy"]) <= mean(by_group["light"]) - 0.4:
        names = ", ".join(FULL[d] for d in DAYS if d in heavy)
        insight = (f"On your heavier days ({names}) you check in feeling lower: {mean(by_group['heavy'])} vs "
                   f"{mean(by_group['light'])} out of 5 on lighter days. Protect one free period on those days for a short reset.")
    elif linked:
        insight = "Your mood holds steady even on your heavier days. Whatever you're doing in your breaks, keep it going."
    else:
        insight = f"You teach {teaching} periods a week, about {hours} hours in class."
        if heaviest:
            insight += f" {FULL[heaviest]} is your heaviest day with {per_day[heaviest]} periods."
        insight += " Check in after school for a week and I'll show how your workload links to your mood."
    if no_break:
        insight += f" No free period on {', '.join(FULL[d] for d in no_break)}: try a 1-minute breath between classes."

    return {"per_day": per_day, "teaching": teaching, "hours": hours, "heaviest": heaviest, "no_break": no_break,
            "insight": insight, "linked": linked,
            "heavy_mood": mean(by_group["heavy"]) if by_group["heavy"] else None,
            "light_mood": mean(by_group["light"]) if by_group["light"] else None}


def free_periods_today(tt: dict, weekday: int) -> list[int]:
    row = tt["days"][DAYS[weekday]] if weekday <= 5 else []
    return [i + 1 for i, v in enumerate(row) if not v] if any(row) else []  # no classes = not a school day
