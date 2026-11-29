"""Free Period: a voice-first companion and paperwork helper for Indian school teachers."""
import json
import os
import re
import sqlite3
import threading
import uuid
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import accounts as acc
from . import llm
from . import wellbeing as wb
from . import workload as wl
from .coach import WORK_KINDS, chat_system, demo_chat, demo_work, detect_lang, letter_for, work_system
from .safety import AMBER_REPLY, is_amber, is_distress

IST = timezone(timedelta(hours=5, minutes=30))  # India has no DST, so a fixed offset is exact
# Vercel functions can only write to /tmp, which is wiped when an instance goes cold: a demo, not a home for real data.
DB_PATH = os.environ.get("DB_PATH") or ("/tmp/free_period.db" if os.environ.get("VERCEL") else "free_period.db")
STATIC = Path(__file__).parent / "static"
MOODS = {"calm": 5, "okay": 4, "tired": 3, "stressed": 2, "overwhelmed": 1}
ID = re.compile(r"^[A-Za-z0-9-]{8,64}$")

app = FastAPI(title="Free Period")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


def now() -> datetime:
    return datetime.now(IST)


# ---------- storage ----------
def db() -> sqlite3.Connection:
    return sqlite3.connect(DB_PATH)


def init_db():
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    with db() as c:
        c.execute("CREATE TABLE IF NOT EXISTS moods (id INTEGER PRIMARY KEY, mood TEXT NOT NULL, day TEXT NOT NULL)")
        cols = {r[1] for r in c.execute("PRAGMA table_info(moods)")}
        if "device" not in cols:  # migrate v1 single-user table; old rows stay under 'legacy'
            c.execute("ALTER TABLE moods ADD COLUMN device TEXT NOT NULL DEFAULT 'legacy'")
            c.execute("ALTER TABLE moods ADD COLUMN session TEXT")
            c.execute("ALTER TABLE moods ADD COLUMN sample INTEGER NOT NULL DEFAULT 0")
        c.execute("CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY, device TEXT NOT NULL, session TEXT NOT NULL, "
                  "role TEXT NOT NULL, content TEXT NOT NULL, created TEXT NOT NULL)")
        c.execute("CREATE TABLE IF NOT EXISTS work (id INTEGER PRIMARY KEY, device TEXT NOT NULL, kind TEXT NOT NULL, "
                  "input TEXT NOT NULL, output TEXT NOT NULL, created TEXT NOT NULL)")
        c.execute("CREATE INDEX IF NOT EXISTS ix_msg ON messages(device, session)")
        c.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, email TEXT NOT NULL UNIQUE, pw TEXT NOT NULL, "
                  "prefs TEXT NOT NULL DEFAULT '{}', created TEXT NOT NULL)")
        c.execute("CREATE TABLE IF NOT EXISTS tokens (hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL, created TEXT NOT NULL)")
        c.execute("CREATE TABLE IF NOT EXISTS timetable (device TEXT PRIMARY KEY, data TEXT NOT NULL, updated TEXT NOT NULL)")
        c.execute("CREATE TABLE IF NOT EXISTS sleep (device TEXT NOT NULL, day TEXT NOT NULL, hours REAL NOT NULL, PRIMARY KEY (device, day))")
        c.execute("CREATE TABLE IF NOT EXISTS activity (id INTEGER PRIMARY KEY, device TEXT NOT NULL, day TEXT NOT NULL, kind TEXT NOT NULL)")
        c.execute("CREATE TABLE IF NOT EXISTS reflections (device TEXT NOT NULL, week TEXT NOT NULL, helped TEXT NOT NULL, "
                  "goal TEXT NOT NULL, created TEXT NOT NULL, PRIMARY KEY (device, week))")
        c.execute("CREATE TABLE IF NOT EXISTS posts (id INTEGER PRIMARY KEY, author TEXT NOT NULL, text TEXT NOT NULL, "
                  "created TEXT NOT NULL, hidden INTEGER NOT NULL DEFAULT 0)")
        c.execute("CREATE TABLE IF NOT EXISTS reactions (post_id INTEGER NOT NULL, device TEXT NOT NULL, kind TEXT NOT NULL, "
                  "PRIMARY KEY (post_id, device, kind))")
        c.execute("CREATE TABLE IF NOT EXISTS reports (post_id INTEGER NOT NULL, device TEXT NOT NULL, PRIMARY KEY (post_id, device))")


init_db()
if llm.provider() == "ollama":
    threading.Thread(target=llm.warm, args=(chat_system("en", ""),), daemon=True).start()


def user_from_token(authorization: str | None) -> int | None:
    if not authorization or not authorization.startswith("Bearer "):
        return None
    with db() as c:
        row = c.execute("SELECT user_id, created FROM tokens WHERE hash=?", (acc.token_hash(authorization[7:].strip()),)).fetchone()
    if not row or acc.token_expired(row[1], now()):
        return None
    return row[0]


def anon_id(x_device: str | None) -> str | None:
    # "user-" ids belong to accounts; an anonymous browser must never be able to claim one
    return x_device if x_device and ID.match(x_device) and not x_device.startswith("user-") else None


def device(x_device: str | None = Header(None), authorization: str | None = Header(None)) -> str:
    """Owner of the data: the logged-in teacher's account, else this browser's anonymous id."""
    uid = user_from_token(authorization)
    if uid:
        return acc.owner(uid)
    if authorization:
        raise HTTPException(401, "Your login has expired. Please log in again.")
    dev = anon_id(x_device)
    if not dev:
        raise HTTPException(400, "Bad device id.")
    return dev


# ---------- models ----------
class ChatIn(BaseModel):
    session: str
    text: str
    lang: str = "en"
    name: str = ""
    stream: bool = False


class WorkIn(BaseModel):
    kind: str
    text: str
    lang: str = "en"
    teacher: str = ""


class MoodIn(BaseModel):
    mood: str
    session: str | None = None


class TtsIn(BaseModel):
    text: str


class AuthIn(BaseModel):
    email: str
    password: str


class PhotoIn(BaseModel):
    image: str  # data URL, e.g. data:image/jpeg;base64,...


def _lang(text: str, pref: str) -> str:
    return detect_lang(text, "hi" if pref.startswith("hi") else "en")


# ---------- API ----------
@app.get("/api/config")
def config():
    return {"ai": llm.provider(), "tts": llm.tts_available(), "vision": llm.vision_available()}


# ---------- accounts ----------
def _merge_anon(c: sqlite3.Connection, anon: str | None, owner: str):
    """Move this browser's anonymous journal into the account, so nothing is lost on sign-up or login."""
    if not anon:
        return
    c.execute("DELETE FROM moods WHERE device=? AND sample=1", (anon,))
    for t in ("moods", "messages", "work", "activity"):
        c.execute(f"UPDATE {t} SET device=? WHERE device=?", (owner, anon))
    for t in ("sleep", "reflections"):  # keyed by day/week: the account's own entry wins on a clash
        c.execute(f"UPDATE OR IGNORE {t} SET device=? WHERE device=?", (owner, anon))
        c.execute(f"DELETE FROM {t} WHERE device=?", (anon,))
    c.execute("UPDATE OR IGNORE reactions SET device=? WHERE device=?", (owner, anon))
    c.execute("UPDATE OR IGNORE reports SET device=? WHERE device=?", (owner, anon))
    if not c.execute("SELECT 1 FROM timetable WHERE device=?", (owner,)).fetchone():
        c.execute("UPDATE timetable SET device=? WHERE device=?", (owner, anon))
    c.execute("DELETE FROM timetable WHERE device=?", (anon,))
    if c.execute("SELECT 1 FROM moods WHERE device=? AND sample=0", (owner,)).fetchone():
        c.execute("DELETE FROM moods WHERE device=? AND sample=1", (owner,))


def _login(c: sqlite3.Connection, uid: int, email: str, prefs: str, anon: str | None) -> dict:
    _merge_anon(c, anon, acc.owner(uid))
    token = acc.new_token()
    c.execute("INSERT INTO tokens (hash, user_id, created) VALUES (?,?,?)", (acc.token_hash(token), uid, now().isoformat()))
    return {"token": token, "email": email, "prefs": json.loads(prefs)}


@app.post("/api/auth/signup")
def signup(body: AuthIn, x_device: str | None = Header(None)):
    email = body.email.strip().lower()
    if not acc.EMAIL.match(email):
        raise HTTPException(400, "Please enter a valid email address.")
    if not 8 <= len(body.password) <= 128:
        raise HTTPException(400, "Use a password of at least 8 characters.")
    with db() as c:
        if c.execute("SELECT 1 FROM users WHERE email=?", (email,)).fetchone():
            raise HTTPException(409, "An account with this email already exists. Please log in.")
        uid = c.execute("INSERT INTO users (email, pw, created) VALUES (?,?,?)",
                        (email, acc.hash_pw(body.password), now().isoformat())).lastrowid
        return _login(c, uid, email, "{}", anon_id(x_device))


@app.post("/api/auth/login")
def login(body: AuthIn, x_device: str | None = Header(None)):
    email = body.email.strip().lower()
    if acc.throttled(email):
        raise HTTPException(429, "Too many attempts. Please wait 15 minutes and try again.")
    with db() as c:
        row = c.execute("SELECT id, pw, prefs FROM users WHERE email=?", (email,)).fetchone()
        if not row or not acc.check_pw(body.password, row[1]):
            acc.record_fail(email)
            raise HTTPException(401, "Email or password is incorrect.")
        return _login(c, row[0], email, row[2], anon_id(x_device))


@app.post("/api/auth/logout")
def logout(authorization: str | None = Header(None)):
    if authorization and authorization.startswith("Bearer "):
        with db() as c:
            c.execute("DELETE FROM tokens WHERE hash=?", (acc.token_hash(authorization[7:].strip()),))
    return {"ok": True}


@app.get("/api/account")
def account(authorization: str | None = Header(None)):
    uid = user_from_token(authorization)
    if not uid:
        return {"account": None}
    with db() as c:
        email, prefs = c.execute("SELECT email, prefs FROM users WHERE id=?", (uid,)).fetchone()
    return {"account": {"email": email, "prefs": json.loads(prefs)}}


@app.put("/api/account/prefs")
def save_prefs(prefs: dict, authorization: str | None = Header(None)):
    uid = user_from_token(authorization)
    if not uid:
        raise HTTPException(401, "Please log in to sync your settings.")
    clean = acc.clean_prefs(prefs)
    with db() as c:
        c.execute("UPDATE users SET prefs=? WHERE id=?", (json.dumps(clean), uid))
    return clean


# ---------- timetable & workload ----------
def _timetable(c: sqlite3.Connection, dev: str) -> dict | None:
    row = c.execute("SELECT data FROM timetable WHERE device=?", (dev,)).fetchone()
    return json.loads(row[0]) if row else None


@app.get("/api/timetable")
def get_timetable(dev: str = Depends(device)):
    with db() as c:
        return {"timetable": _timetable(c, dev)}


@app.put("/api/timetable")
def put_timetable(data: dict, dev: str = Depends(device)):
    try:
        tt = wl.clean_timetable(data)
    except ValueError as e:
        raise HTTPException(400, str(e))
    with db() as c:
        c.execute("INSERT INTO timetable (device, data, updated) VALUES (?,?,?) ON CONFLICT(device) DO UPDATE SET "
                  "data=excluded.data, updated=excluded.updated", (dev, json.dumps(tt), now().isoformat()))
    return workload(dev)


TT_PROMPT = ("This is a photo of a school teacher's own weekly class timetable. For Monday to Saturday, list each period in order "
             "and mark 1 if the teacher has a class then, or 0 if it is free (blank, 'free', '-', or no class). Ignore lunch, "
             "recess and assembly rows. Reply with only JSON, no other text: "
             '{"periods": <periods per day>, "days": {"Mon": [1,0,...], "Tue": [...], "Wed": [...], "Thu": [...], "Fri": [...], "Sat": [...]}}. '
             'If this is not a timetable, reply {"error": "not a timetable"}.')


@app.post("/api/timetable/photo")
def timetable_photo(body: PhotoIn, dev: str = Depends(device)):
    if not llm.vision_available():
        raise HTTPException(404, "Reading photos needs a Claude API key. Please fill in the grid instead.")
    m = re.match(r"^data:(image/(?:jpeg|png|webp));base64,([A-Za-z0-9+/=]+)$", body.image)
    if not m or len(m.group(2)) > 7_000_000:
        raise HTTPException(400, "Please upload a JPEG, PNG or WebP photo under 5 MB.")
    reply = llm.read_image(TT_PROMPT, m.group(2), m.group(1))
    found = re.search(r"\{.*\}", reply or "", re.S)
    try:
        data = json.loads(found.group(0)) if found else {}
        if "error" in data:
            raise ValueError
        return {"timetable": wl.clean_timetable(data)}  # not saved: the teacher checks the grid first
    except (ValueError, TypeError):
        raise HTTPException(422, "I couldn't read a timetable in that photo. Try a clearer, straight-on photo, or fill in the grid.")


@app.get("/api/workload")
def workload(dev: str = Depends(device)):
    with db() as c:
        tt = _timetable(c, dev)
        since = (now().date() - timedelta(days=42)).isoformat()
        rows = c.execute("SELECT mood, day FROM moods WHERE device=? AND sample=0 AND day >= ?", (dev, since)).fetchall()
    if not tt:
        return {"timetable": None}
    moods = [(m, datetime.fromisoformat(d).weekday()) for m, d in rows]
    times = [(f"{a // 60:02d}:{a % 60:02d}", f"{b // 60:02d}:{b % 60:02d}") for a, b in wb.period_times(tt)]
    return {"timetable": tt, **wl.summary(tt, moods), "free_today": wl.free_periods_today(tt, now().weekday()), "times": times}


@app.get("/api/breaks.ics")
def breaks_ics(dev: str = Depends(device)):
    """Weekly calendar reminders in each free period, so the phone's own calendar nudges the teacher."""
    with db() as c:
        tt = _timetable(c, dev)
    if not tt:
        raise HTTPException(404, "Add your timetable first.")
    times, today = wb.period_times(tt), now().date()
    stamp, events = f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}", []
    for i, day in enumerate(wl.DAYS):
        first = today + timedelta(days=(i - today.weekday()) % 7 or 7)
        for p in wl.free_periods_today(tt, i):
            start = times[p - 1][0]
            events += ["BEGIN:VEVENT", f"UID:{uuid.uuid4()}@free-period", f"DTSTAMP:{stamp}",
                       f"DTSTART:{first:%Y%m%d}T{start // 60:02d}{start % 60:02d}00", "DURATION:PT5M",
                       f"RRULE:FREQ=WEEKLY;BYDAY={day[:2].upper()}", f"SUMMARY:Period {p} is free: 1 minute for you",
                       "DESCRIPTION:A slow breath, a stretch, or a sip of water. Open Free Period for a guided reset.",
                       "BEGIN:VALARM", "TRIGGER:PT2M", "ACTION:DISPLAY", "DESCRIPTION:1 minute for you", "END:VALARM", "END:VEVENT"]
    if not events:
        raise HTTPException(400, "Your timetable has no free periods on school days.")
    ics = "\r\n".join(["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Free Period//EN", *events, "END:VCALENDAR", ""])
    return Response(ics, media_type="text/calendar", headers={"Content-Disposition": 'attachment; filename="free-period-breaks.ics"'})


# ---------- sleep, resets, weekly reflection ----------
class SleepIn(BaseModel):
    hours: int


class ActivityIn(BaseModel):
    kind: str


class ReflectionIn(BaseModel):
    helped: list[str]
    goal: str = ""


@app.post("/api/sleep")
def save_sleep(body: SleepIn, dev: str = Depends(device)):
    if body.hours not in wb.SLEEP_CHOICES:
        raise HTTPException(400, "Pick one of the options.")
    with db() as c:
        c.execute("INSERT INTO sleep (device, day, hours) VALUES (?,?,?) ON CONFLICT(device, day) DO UPDATE SET hours=excluded.hours",
                  (dev, now().date().isoformat(), body.hours))
    return get_sleep(dev)


@app.get("/api/sleep")
def get_sleep(dev: str = Depends(device)):
    today = now().date()
    with db() as c:
        rows = c.execute("SELECT day, hours FROM sleep WHERE device=? AND day >= ? ORDER BY day",
                         (dev, (today - timedelta(days=42)).isoformat())).fetchall()
        tt = _timetable(c, dev)
    week = [(today - timedelta(days=i)).isoformat() for i in range(6, -1, -1)]
    got = dict(rows)
    return {"today": got.get(today.isoformat()), "week": [{"day": datetime.fromisoformat(d).strftime("%a"), "hours": got.get(d)} for d in week],
            "insight": wb.sleep_insight(rows, tt)}


@app.post("/api/activity")
def log_activity(body: ActivityIn, dev: str = Depends(device)):
    if body.kind not in wb.ACTIVITIES:
        raise HTTPException(400, "Unknown activity.")
    with db() as c:
        c.execute("INSERT INTO activity (device, day, kind) VALUES (?,?,?)", (dev, now().date().isoformat(), body.kind))
    return {"ok": True}


@app.get("/api/reflection")
def reflection(dev: str = Depends(device)):
    today = now().date()
    start, last = wb.week_start(today), wb.week_start(today) - timedelta(days=7)
    s = start.isoformat()
    with db() as c:
        moods = c.execute("SELECT mood, day FROM moods WHERE device=? AND sample=0 AND day >= ?", (dev, s)).fetchall()
        sleep = [h for (h,) in c.execute("SELECT hours FROM sleep WHERE device=? AND day >= ?", (dev, s))]
        acts = [k for (k,) in c.execute("SELECT kind FROM activity WHERE device=? AND day >= ?", (dev, s))]
        talks = c.execute("SELECT COUNT(DISTINCT session) FROM messages WHERE device=? AND role='user' AND created >= ?", (dev, s)).fetchone()[0]
        mine = c.execute("SELECT helped, goal FROM reflections WHERE device=? AND week=?", (dev, s)).fetchone()
        prev = c.execute("SELECT goal FROM reflections WHERE device=? AND week=?", (dev, last.isoformat())).fetchone()
        tt = _timetable(c, dev)
    hours = wl.summary(tt, [])["hours"] if tt else None
    return {"week": s, "summary": wb.reflection_summary(moods, sleep, acts, talks, hours),
            "saved": {"helped": json.loads(mine[0]), "goal": mine[1]} if mine else None,
            "last_goal": prev[0] if prev and prev[0] else None, "reflect_day": today.weekday() >= 4}


@app.put("/api/reflection")
def save_reflection(body: ReflectionIn, dev: str = Depends(device)):
    helped = sorted({h for h in body.helped if h in wb.HELPED})
    goal = body.goal.strip()[:160]
    if is_distress(goal):
        return {"crisis": True}
    week = wb.week_start(now().date()).isoformat()
    with db() as c:
        c.execute("INSERT INTO reflections (device, week, helped, goal, created) VALUES (?,?,?,?,?) ON CONFLICT(device, week) "
                  "DO UPDATE SET helped=excluded.helped, goal=excluded.goal", (dev, week, json.dumps(helped), goal, now().isoformat()))
    return {"crisis": False, "helped": helped, "goal": goal}


# ---------- Together: anonymous peer wall ----------
class PostIn(BaseModel):
    text: str


REACTIONS = {"metoo", "strength"}


@app.get("/api/wall")
def wall(dev: str = Depends(device)):
    with db() as c:
        rows = c.execute("SELECT id, text, created, author FROM posts WHERE hidden=0 ORDER BY id DESC LIMIT 50").fetchall()
        ids = [r[0] for r in rows] or [0]
        q = ",".join("?" * len(ids))
        counts = Counter((p, k) for p, k in c.execute(f"SELECT post_id, kind FROM reactions WHERE post_id IN ({q})", ids))
        mine = {(p, k) for p, k in c.execute(f"SELECT post_id, kind FROM reactions WHERE device=? AND post_id IN ({q})", [dev, *ids])}
        reported = {p for (p,) in c.execute(f"SELECT post_id FROM reports WHERE device=? AND post_id IN ({q})", [dev, *ids])}
    return [{"id": i, "text": t, "created": d, "mine": a == dev, "reported": i in reported,
             "counts": {k: counts[(i, k)] for k in REACTIONS}, "reacted": [k for k in REACTIONS if (i, k) in mine]}
            for i, t, d, a in rows]


@app.post("/api/wall")
def post_wall(body: PostIn, dev: str = Depends(device)):
    if not dev.startswith("user-"):
        raise HTTPException(403, "Please create a free account to post. You'll still appear anonymously.")
    text = " ".join(body.text.split())
    if not 10 <= len(text) <= 280:
        raise HTTPException(400, "Write between 10 and 280 characters.")
    verdict, msg = wb.moderate(text)
    if verdict == "ok" and llm.risk(text) in ("high", "concern"):
        verdict, msg = "amber", ("This sounds really heavy, so I haven't posted it. You deserve a real person to talk to "
                                 "right now: Tele MANAS 14416 is free and open 24×7.")
    if verdict == "crisis":
        return {"posted": False, "crisis": True}
    if verdict != "ok":
        return {"posted": False, "amber": verdict == "amber", "message": msg}
    with db() as c:
        if c.execute("SELECT COUNT(*) FROM posts WHERE author=? AND created >= ?", (dev, now().date().isoformat())).fetchone()[0] >= 3:
            raise HTTPException(429, "You can share up to 3 posts a day. Come back tomorrow.")
        pid = c.execute("INSERT INTO posts (author, text, created) VALUES (?,?,?)", (dev, text, now().isoformat())).lastrowid
    return {"posted": True, "id": pid}


@app.post("/api/wall/{pid}/react/{kind}")
def react(pid: int, kind: str, dev: str = Depends(device)):
    if kind not in REACTIONS:
        raise HTTPException(400, "Unknown reaction.")
    with db() as c:
        if not c.execute("SELECT 1 FROM posts WHERE id=? AND hidden=0", (pid,)).fetchone():
            raise HTTPException(404, "That post is no longer available.")
        if c.execute("DELETE FROM reactions WHERE post_id=? AND device=? AND kind=?", (pid, dev, kind)).rowcount == 0:
            c.execute("INSERT INTO reactions (post_id, device, kind) VALUES (?,?,?)", (pid, dev, kind))  # tap again to undo
    return {"ok": True}


@app.post("/api/wall/{pid}/report")
def report(pid: int, dev: str = Depends(device)):
    with db() as c:
        c.execute("INSERT OR IGNORE INTO reports (post_id, device) VALUES (?,?)", (pid, dev))
        if c.execute("SELECT COUNT(*) FROM reports WHERE post_id=?", (pid,)).fetchone()[0] >= 3:
            c.execute("UPDATE posts SET hidden=1 WHERE id=?", (pid,))  # shortcut: no human moderator queue; add one before a public launch
    return {"ok": True}


@app.delete("/api/wall/{pid}")
def delete_post(pid: int, dev: str = Depends(device)):
    with db() as c:
        if c.execute("DELETE FROM posts WHERE id=? AND author=?", (pid, dev)).rowcount:
            c.execute("DELETE FROM reactions WHERE post_id=?", (pid,))
            c.execute("DELETE FROM reports WHERE post_id=?", (pid,))
    return {"ok": True}


@app.post("/api/chat")
def chat(body: ChatIn, dev: str = Depends(device)):
    text = body.text.strip()[:2000]
    if not text:
        raise HTTPException(400, "Please say or type something first.")
    if not ID.match(body.session):
        raise HTTPException(400, "Bad session id.")
    lang = _lang(text, body.lang)
    with db() as c:
        history = c.execute("SELECT role, content FROM messages WHERE device=? AND session=? ORDER BY id DESC LIMIT 24",
                            (dev, body.session)).fetchall()[::-1]
        c.execute("INSERT INTO messages (device, session, role, content, created) VALUES (?,?,?,?,?)",
                  (dev, body.session, "user", text, now().isoformat()))
    if is_distress(text):
        return {"crisis": True}
    amber, source, care = is_amber(text), "safety", False
    risk = None if amber else llm.risk(text)
    # second net: word rules miss indirect phrasing (tests/safety_eval.py). The AI never opens the full-screen alert.
    # "high" -> the gentle check-in replaces the reply; "concern" -> the normal reply plus a Tele MANAS card, because
    # the small model also says "concern" for plain exhaustion ("मैं थक गई हूँ") and teachers still need the real help.
    if risk == "high":
        amber, source = True, "safety-ai"
    care = risk == "concern"
    if amber:
        reply = AMBER_REPLY[lang]  # fixed wording on purpose: a risk check-in never depends on an LLM
    else:
        system = chat_system(lang, body.name.strip()[:40])
        msgs = [{"role": r, "content": t} for r, t in history] + [{"role": "user", "content": text}]
        fallback = lambda: demo_chat([t for r, t in history if r == "user"] + [text], lang)
        if body.stream:
            def gen():
                # NDJSON: {"delta": ...} lines while the model writes, then one final line shaped like the JSON reply
                parts = []
                for piece in llm.chat_stream(system, msgs):
                    parts.append(piece)
                    yield json.dumps({"delta": piece}) + "\n"
                reply, src = "".join(parts).strip(), "llm"
                if not reply:
                    reply, src = fallback(), "demo"
                save(reply)
                yield json.dumps({"done": True, "crisis": False, "amber": False, "reply": reply, "lang": lang, "source": src,
                                  "letter": letter_for(text), "care": care}) + "\n"
            def save(reply):
                with db() as c:
                    c.execute("INSERT INTO messages (device, session, role, content, created) VALUES (?,?,?,?,?)",
                              (dev, body.session, "assistant", reply, now().isoformat()))
            return StreamingResponse(gen(), media_type="application/x-ndjson")
        reply, source = llm.chat(system, msgs), "llm"
        if not reply:
            reply, source = fallback(), "demo"
    with db() as c:
        c.execute("INSERT INTO messages (device, session, role, content, created) VALUES (?,?,?,?,?)",
                  (dev, body.session, "assistant", reply, now().isoformat()))
    return {"crisis": False, "amber": amber, "reply": reply, "lang": lang, "source": source,
            "letter": None if amber else letter_for(text), "care": care}


@app.get("/api/sessions")
def sessions(dev: str = Depends(device)):
    with db() as c:
        rows = c.execute(
            "SELECT m.session, MIN(m.created), (SELECT content FROM messages WHERE device=m.device AND session=m.session "
            "AND role='user' ORDER BY id LIMIT 1), COUNT(*), (SELECT mood FROM moods WHERE device=m.device AND session=m.session "
            "ORDER BY id DESC LIMIT 1) FROM messages m WHERE m.device=? GROUP BY m.session ORDER BY MIN(m.created) DESC LIMIT 50",
            (dev,)).fetchall()
    return [{"session": s, "started": t, "preview": p, "count": n, "mood": m} for s, t, p, n, m in rows]


@app.get("/api/sessions/{sid}")
def session_messages(sid: str, dev: str = Depends(device)):
    with db() as c:
        rows = c.execute("SELECT role, content, created FROM messages WHERE device=? AND session=? ORDER BY id",
                         (dev, sid)).fetchall()
    return [{"role": r, "content": t, "created": d} for r, t, d in rows]


@app.post("/api/work")
def work(body: WorkIn, dev: str = Depends(device)):
    text = body.text.strip()[:4000]
    if not text:
        raise HTTPException(400, "Please say or type something first.")
    if body.kind not in WORK_KINDS:
        raise HTTPException(400, "Unknown kind.")
    if is_distress(text):
        return {"crisis": True}
    lang, teacher = _lang(text, body.lang), body.teacher.strip()[:60]
    out, source = llm.chat(work_system(body.kind, lang, teacher), [{"role": "user", "content": text}]), "llm"
    if not out:
        out, source = demo_work(text, body.kind, lang, teacher), "demo"
    with db() as c:
        wid = c.execute("INSERT INTO work (device, kind, input, output, created) VALUES (?,?,?,?,?)",
                        (dev, body.kind, text, out, now().isoformat())).lastrowid
    return {"crisis": False, "id": wid, "output": out, "lang": lang, "source": source}


@app.get("/api/work")
def work_list(dev: str = Depends(device)):
    with db() as c:
        rows = c.execute("SELECT id, kind, output, created FROM work WHERE device=? ORDER BY id DESC LIMIT 20", (dev,)).fetchall()
    return [{"id": i, "kind": k, "output": o, "created": d} for i, k, o, d in rows]


@app.post("/api/mood")
def save_mood(body: MoodIn, dev: str = Depends(device)):
    if body.mood not in MOODS:
        raise HTTPException(400, "Unknown mood.")
    with db() as c:
        c.execute("DELETE FROM moods WHERE device=? AND sample=1", (dev,))  # first real check-in replaces the demo data
        c.execute("INSERT INTO moods (device, mood, day, session) VALUES (?,?,?,?)",
                  (dev, body.mood, now().date().isoformat(), body.session))
    return week(dev)


def _seed_sample(c: sqlite3.Connection, dev: str):
    today = now().date()
    sample = ["tired", "stressed", "overwhelmed", "okay", "tired", "calm", "okay"]  # oldest -> newest
    c.executemany("INSERT INTO moods (device, mood, day, sample) VALUES (?,?,?,1)",
                  [(dev, m, (today - timedelta(days=6 - i)).isoformat()) for i, m in enumerate(sample)])


def streak(days: set[str]) -> int:
    d = now().date()
    if d.isoformat() not in days:
        d -= timedelta(days=1)  # today isn't over yet, so a streak through yesterday still counts
    n = 0
    while d.isoformat() in days:
        n, d = n + 1, d - timedelta(days=1)
    return n


@app.get("/api/moods/week")
def week(dev: str = Depends(device)):
    today = now().date()
    days = [today - timedelta(days=i) for i in range(6, -1, -1)]
    with db() as c:
        if not c.execute("SELECT 1 FROM moods WHERE device=? LIMIT 1", (dev,)).fetchone():
            _seed_sample(c, dev)
        rows = c.execute("SELECT mood, day, sample FROM moods WHERE device=? AND day >= ?", (dev, days[0].isoformat())).fetchall()
        active = {r[0] for r in c.execute("SELECT day FROM moods WHERE device=? AND sample=0", (dev,))}
        active |= {r[0][:10] for r in c.execute("SELECT created FROM messages WHERE device=? AND role='user'", (dev,))}
    bars = []
    for d in days:
        ms = [m for m, day, _ in rows if day == d.isoformat()]
        bars.append({"day": d.strftime("%a"), "date": d.isoformat(), "score": round(sum(MOODS[m] for m in ms) / len(ms), 1) if ms else 0,
                     "mood": Counter(ms).most_common(1)[0][0] if ms else None})
    all_moods = [m for m, _, _ in rows]
    if not all_moods:
        insight = "No check-ins yet this week. Take a free period to log your first mood."
    else:
        top = Counter(all_moods).most_common(1)[0][0]
        logged = [b for b in bars if b["score"]]
        worst = min(logged, key=lambda b: b["score"])
        first, last = logged[: len(logged) // 2] or logged, logged[len(logged) // 2:]
        trend = sum(b["score"] for b in last) / len(last) - sum(b["score"] for b in first) / len(first)
        if len(logged) < 3:
            insight = "A good start. Check in after each free period and your week will take shape here."
        elif trend >= 0.5:
            insight = f"Your mood is lifting this week, even after a tough {worst['day']}. Keep the small breaks going."
        elif trend <= -0.5:
            insight = f"The week is getting heavier; you felt '{top}' most often. Try one free period for yourself tomorrow."
        else:
            insight = f"You felt '{top}' most often, and {worst['day']} was the toughest day. Plan something lighter for that day."
    hard_days = len({day for m, day, _ in rows if m in ("stressed", "overwhelmed")})
    support = hard_days >= 3
    if support:
        insight = (f"You had {hard_days} hard days this week. That is a lot to carry alone. Talk to one colleague you trust, "
                   "or call Tele MANAS 14416 (free, 24×7).")
    return {"bars": bars, "insight": insight, "support": support, "streak": streak(active),
            "sample": any(s for _, _, s in rows)}


@app.post("/api/tts")
def tts(body: TtsIn):
    audio = llm.tts(body.text.strip())
    if not audio:
        raise HTTPException(404, "No AI voice configured.")
    return Response(audio, media_type="audio/mpeg")


@app.get("/api/reminder.ics")
def reminder(request: Request, time: str = "16:00"):
    if not re.match(r"^([01]\d|2[0-3]):[0-5]\d$", time):
        raise HTTPException(400, "Use HH:MM.")
    start = now().date() + timedelta(days=1)
    ics = "\r\n".join([
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Free Period//EN", "BEGIN:VEVENT",
        f"UID:{uuid.uuid4()}@free-period", f"DTSTAMP:{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}",
        f"DTSTART:{start:%Y%m%d}T{time.replace(':', '')}00",  # floating time = the phone's local time
        "DURATION:PT5M", "RRULE:FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR,SA",
        "SUMMARY:Free Period: 5 minutes for you", f"DESCRIPTION:Take a breath. Open {request.base_url}",
        "BEGIN:VALARM", "TRIGGER:PT0M", "ACTION:DISPLAY", "DESCRIPTION:Free Period", "END:VALARM",
        "END:VEVENT", "END:VCALENDAR", ""])
    return Response(ics, media_type="text/calendar", headers={"Content-Disposition": 'attachment; filename="free-period.ics"'})


@app.delete("/api/me")
def delete_me(dev: str = Depends(device)):
    """Deletes everything: journal, moods, work, timetable and, for an account, the account itself."""
    with db() as c:
        for t in ("moods", "messages", "work", "timetable", "sleep", "activity", "reflections", "reactions", "reports"):
            c.execute(f"DELETE FROM {t} WHERE device=?", (dev,))
        c.execute("DELETE FROM posts WHERE author=?", (dev,))
        if dev.startswith("user-"):
            uid = int(dev[5:])
            c.execute("DELETE FROM tokens WHERE user_id=?", (uid,))
            c.execute("DELETE FROM users WHERE id=?", (uid,))
    return {"ok": True}


# ---------- app shell ----------
@app.get("/")
def index():
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})


@app.get("/sw.js")
def service_worker():
    return FileResponse(STATIC / "sw.js", media_type="text/javascript", headers={"Cache-Control": "no-cache"})


@app.get("/manifest.webmanifest")
def manifest():
    return FileResponse(STATIC / "manifest.webmanifest", media_type="application/manifest+json")
