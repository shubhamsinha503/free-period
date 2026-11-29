"""Sleep patterns, weekly reflection summary, period clock times and peer-wall moderation. Plain rules, no AI."""
import re
from collections import Counter
from datetime import date, timedelta

from .safety import is_amber, is_distress, norm
from .workload import DAYS, FULL, SCORE

SLEEP_CHOICES = (4, 5, 6, 7, 8, 9)  # 4 = "4 or less", 9 = "9+"
ACTIVITIES = {"breathe", "ground", "relax", "stretch", "talk"}
HELPED = {"breathing", "talking", "grounding", "relaxing", "stretching", "sleep", "colleague", "family", "walk", "prayer"}


# ---------- sleep ----------
def sleep_insight(rows: list[tuple[str, float]], tt: dict | None) -> str:
    """rows: (day ISO, hours) where hours = sleep the night BEFORE that day."""
    if len(rows) < 3:
        return "Log your sleep for a few mornings and I'll show your pattern here."
    mean = lambda xs: round(sum(xs) / len(xs), 1)
    hours = [h for _, h in rows]
    by_wd: dict[int, list[float]] = {}
    for d, h in rows:
        by_wd.setdefault(date.fromisoformat(d).weekday(), []).append(h)
    if tt:
        per_day = {i: sum(tt["days"][DAYS[i]]) for i in range(6)}
        school = [i for i in range(6) if per_day[i]]
        avg = sum(per_day[i] for i in school) / len(school) if school else 0
        heavy = [h for i in school if per_day[i] > avg for h in by_wd.get(i, [])]
        light = [h for i in school if per_day[i] <= avg for h in by_wd.get(i, [])]
        if len(heavy) >= 2 and len(light) >= 2 and mean(heavy) <= mean(light) - 0.5:
            return (f"You sleep about {mean(heavy)} hours before your heavier school days, vs {mean(light)} before lighter ones. "
                    "A wind-down routine on those evenings could help.")
    worst = min(by_wd, key=lambda wd: mean(by_wd[wd]))
    msg = f"You average {mean(hours)} hours a night."
    if mean(by_wd[worst]) < mean(hours) - 0.4 and worst < 6:
        msg += f" Your shortest nights are before {FULL[DAYS[worst]]} ({mean(by_wd[worst])} h)."
    if mean(hours) < 6:
        msg += " Under 6 hours makes stress feel heavier. Even 30 minutes more can help."
    return msg


# ---------- weekly reflection ----------
def week_start(d: date) -> date:
    return d - timedelta(days=d.weekday())  # Monday


def reflection_summary(moods: list[tuple[str, str]], sleep: list[float], acts: list[str], talks: int, tt_hours: float | None) -> dict:
    counts = Counter(m for m, _ in moods)
    days = {}
    for m, d in moods:
        days.setdefault(d, []).append(SCORE[m])
    day_avg = {d: sum(v) / len(v) for d, v in days.items()}
    best = max(day_avg, key=day_avg.get) if day_avg else None
    worst = min(day_avg, key=day_avg.get) if day_avg else None
    name = lambda d: FULL.get(date.fromisoformat(d).strftime("%a"), "Sunday") if d else None
    resets = Counter(a for a in acts if a != "talk")
    lines = []
    if moods:
        lines.append(f"You checked in {len(moods)} time{'s' if len(moods) > 1 else ''}, most often feeling '{counts.most_common(1)[0][0]}'.")
        if best and worst and best != worst:
            lines.append(f"Your best day was {name(best)}; {name(worst)} was the hardest.")
    else:
        lines.append("No check-ins this week. That's okay. Next week, try one after school.")
    if sum(resets.values()):
        lines.append(f"You took {sum(resets.values())} reset break{'s' if sum(resets.values()) > 1 else ''} for yourself.")
    if talks:
        lines.append(f"You talked things through {talks} time{'s' if talks > 1 else ''}.")
    if sleep:
        lines.append(f"You slept about {round(sum(sleep) / len(sleep), 1)} hours a night.")
    if tt_hours:
        lines.append(f"You taught about {tt_hours} hours.")
    return {"lines": lines, "checkins": len(moods), "resets": dict(resets), "talks": talks,
            "sleep": round(sum(sleep) / len(sleep), 1) if sleep else None, "best": name(best), "worst": name(worst)}


# ---------- period clock ----------
def period_times(tt: dict) -> list[tuple[int, int]]:
    """Start/end minutes-after-midnight for each period, from start time, period length and an optional lunch break."""
    h, m = map(int, tt.get("start", "08:00").split(":"))
    t, out = h * 60 + m, []
    for p in range(1, tt["periods"] + 1):
        out.append((t, t + tt["minutes"]))
        t += tt["minutes"]
        if tt.get("lunch_after") == p:
            t += tt.get("lunch_minutes", 30)
    return out


# ---------- peer wall moderation ----------
CONTACT = re.compile(r"(\+?\d[\d\s-]{8,}\d)|([^\s@]+@[^\s@]+\.\w+)|(https?://|www\.)|(\b\w+\.(com|in|org|net)\b)", re.I)
ABUSE = ["fuck", "bitch", "bastard", "idiot", "chutiya", "madarchod", "behenchod", "bhenchod", "harami", "kutta", "kutti",
         "randi", "saala", "saali", "gaand", "चूतिया", "मादरचोद", "बहनचोद", "हरामी", "कुत्ता", "कुत्ती", "रंडी", "साला"]


def moderate(text: str) -> tuple[str, str]:
    """Returns (verdict, message). Verdicts: ok, crisis, amber, reject."""
    if is_distress(text):
        return "crisis", ""
    if is_amber(text):
        return "amber", ("This sounds really heavy, so I haven't posted it. You deserve a real person to talk to right now: "
                         "Tele MANAS 14416 is free and open 24×7.")
    if CONTACT.search(text):
        return "reject", "To keep everyone safe, please don't share phone numbers, emails or links."
    t = norm(text)
    if any(re.search(r"(?<![a-z])" + re.escape(norm(w)), t) for w in ABUSE):
        return "reject", "Please keep the wall kind. Try saying it without strong words."
    return "ok", ""
