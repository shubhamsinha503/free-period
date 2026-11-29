"""Fill ONE demo account with a believable few weeks of history, for screen recordings and judging.

    docker exec -it free-period-app-1 python -m scripts.seed_demo --email sunita.demo@example.test

- If the account exists (e.g. you just signed up on camera), its past days are filled in and nothing else changes.
- If it doesn't exist, it is created; pass --password, or one is generated and printed once.
- Only days BEFORE today are written (today stays whatever you do live), and running it again replaces them.
- A timetable is added only if the account has none (use --timetable to overwrite).
Never point this at a real teacher's account: it deletes that account's past moods, sleep, resets and chats.
"""
import argparse
import json
import random
import secrets
from datetime import timedelta

from app import accounts as acc
from app import workload as wl
from app.main import db, now

# 35 periods: Thursday is full (no free period) and Thursday/Friday are the heavy days.
TIMETABLE = {"periods": 8, "minutes": 40, "start": "08:00", "lunch_after": 3, "lunch_minutes": 30, "days": {
    "Mon": [1, 1, 0, 1, 1, 0, 1, 0], "Tue": [1, 0, 1, 1, 0, 1, 1, 0], "Wed": [0, 1, 1, 1, 1, 0, 1, 0],
    "Thu": [1, 1, 1, 1, 1, 1, 1, 1], "Fri": [1, 1, 1, 0, 1, 1, 1, 1], "Sat": [1, 1, 1, 0, 1, 1, 0, 0]}}
# weekday -> (mood, hours slept the night before)
THIS_WEEK = {0: ("okay", 7), 1: ("okay", 6), 2: ("tired", 7), 3: ("overwhelmed", 5), 4: ("tired", 5), 5: ("calm", 8)}
HEAVY_MOODS, LIGHT_MOODS = ["stressed", "tired", "overwhelmed", "tired"], ["okay", "calm", "okay", "tired"]
RESETS = ["breathe", "stretch", "breathe", "ground", "stretch"]
CHATS = [("Copy checking took my whole evening again.", "That is a heavy pile. Which one task is due first? Do just that for 25 minutes."),
         ("Survey duty again and no salary for three months.", "Working without pay for months is unjust. Your anger makes complete sense.")]


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--email", required=True)
    p.add_argument("--password")
    p.add_argument("--timetable", action="store_true", help="overwrite the account's timetable with the demo one")
    a = p.parse_args()
    email = a.email.strip().lower()
    if not acc.EMAIL.match(email):
        raise SystemExit("Not a valid email.")
    rnd = random.Random(7)  # same demo every run
    today = now().date()
    start = today - timedelta(days=today.weekday() + 21)  # Monday three weeks before this week
    with db() as c:
        row = c.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone()
        if row:
            uid = row[0]
        else:
            pw = a.password or secrets.token_urlsafe(9)
            if len(pw) < 8:
                raise SystemExit("Password must be at least 8 characters.")
            uid = c.execute("INSERT INTO users (email, pw, created) VALUES (?,?,?)",
                            (email, acc.hash_pw(pw), now().isoformat())).lastrowid
            print(f"Created {email}" + ("" if a.password else f" with password: {pw}"))
        dev, t = acc.owner(uid), today.isoformat()
        # replace earlier seeded/past rows; today is left alone
        c.execute("DELETE FROM moods WHERE device=? AND (sample=1 OR day < ?)", (dev, t))
        for tbl in ("sleep", "activity"):
            c.execute(f"DELETE FROM {tbl} WHERE device=? AND day < ?", (dev, t))
        c.execute("DELETE FROM messages WHERE device=? AND created < ?", (dev, t))
        if a.timetable or not c.execute("SELECT 1 FROM timetable WHERE device=?", (dev,)).fetchone():
            c.execute("INSERT INTO timetable (device, data, updated) VALUES (?,?,?) ON CONFLICT(device) DO UPDATE SET "
                      "data=excluded.data, updated=excluded.updated", (dev, json.dumps(wl.clean_timetable(TIMETABLE)), now().isoformat()))
        week0 = today - timedelta(days=today.weekday())
        moods = sleeps = acts = chats = 0
        d = start
        while d < today:
            wd, iso = d.weekday(), d.isoformat()
            if wd < 6:
                if d >= week0:
                    mood, hours = THIS_WEEK[wd]
                else:
                    heavy = wd in (3, 4)
                    mood = rnd.choice(HEAVY_MOODS if heavy else LIGHT_MOODS)
                    hours = rnd.choice([5, 5, 6] if heavy else [6, 7, 7, 8])
                c.execute("INSERT INTO moods (device, mood, day, sample) VALUES (?,?,?,0)", (dev, mood, iso))
                c.execute("INSERT INTO sleep (device, day, hours) VALUES (?,?,?)", (dev, iso, hours))
                moods, sleeps = moods + 1, sleeps + 1
            d += timedelta(days=1)
        for i, kind in enumerate(RESETS):  # this week's reset breaks, spread over the past days
            day = week0 + timedelta(days=i % max(1, min(6, (today - week0).days)))
            if day < today:
                c.execute("INSERT INTO activity (device, day, kind) VALUES (?,?,?)", (dev, day.isoformat(), kind))
                acts += 1
        for i, (q, r) in enumerate(CHATS):
            day = week0 + timedelta(days=[1, 3][i])
            if day < today:
                sid, at = secrets.token_hex(8), f"{day.isoformat()}T16:{10 + i:02d}:00+05:30"
                c.executemany("INSERT INTO messages (device, session, role, content, created) VALUES (?,?,?,?,?)",
                              [(dev, sid, "user", q, at), (dev, sid, "assistant", r, at)])
                chats += 1
    print(f"Seeded {email}: {moods} mood check-ins, {sleeps} sleep entries, {acts} resets and {chats} conversations, "
          f"from {start} to yesterday. Today ({today:%A}) is untouched.")
    if today.weekday() == 0:
        print("Note: today is Monday, so this week has no past days yet. The weekly review will look empty.")
    elif today.weekday() < 4:
        print("Tip: the weekly review shows 'Time to reflect' from Friday to Sunday.")


if __name__ == "__main__":
    main()
