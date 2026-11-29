import os, tempfile
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "t.db")
for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "OLLAMA_URL"):
    os.environ.pop(k, None)
from fastapi.testclient import TestClient
from app.main import app
from app.safety import is_distress, is_amber
from app.coach import find_stressor, demo_chat
from app.llm import _merge

H = {"X-Device": "device-test-0001"}
c = TestClient(app)


def chat(text, session="session-0001", **kw):
    return c.post("/api/chat", headers=H, json={"session": session, "text": text, **kw}).json()


def test_distress_and_amber_words():
    for t in ["I want to die", "I feel like I should kill myself", "मैं आत्महत्या के बारे में सोचती हूँ",
              "ज़िंदगी खत्म कर दूं", "जिंदगी खत्म", "mujhe marna chahti hoon"]:
        assert is_distress(t), t
    for t in ["I am so tired of checking copies", "आज बहुत थकान है", "the plant will die without water"]:
        assert not is_distress(t), t
    for t in ["I can't do this anymore", "there is no way out", "अब और नहीं होता", "मैं सब पर बोझ हूं", "ab nahi hota yaar"]:
        assert is_amber(t) and not is_distress(t), t
    assert not is_amber("so tired of copies today")


def test_stressors():
    cases = {"SIR duty as BLO till midnight": "election duty", "salary not paid for 4 months": "unpaid salary",
             "मेरा वेतन तीन महीने से नहीं आया": "unpaid salary", "principal shouted at me in staff room": "harassment", "principal gave me more duties": "overload",
             "my transfer is stuck and the commute kills me": "work and family", "कोई नहीं सुनता": "isolation",
             "so many copies to check": "overload", "we need an oblong table": None}  # "blo" must not match mid-word
    for text, name in cases.items():
        s = find_stressor(text)
        assert (s["name"] if s else None) == name, text


def test_demo_conversation_arc():
    # listen and ask -> practical step + breathe -> one good thing -> mood check
    t1 = demo_chat(["salary not paid again"], "en")
    assert "How long has the salary been pending" in t1
    t2 = demo_chat(["salary not paid again", "four months, private school"], "en")
    assert "Labour Commissioner" in t2 and "breathe" in t2
    t3 = demo_chat(["salary not paid again", "four months", "ok"], "en")
    assert "one small thing that went okay" in t3
    assert "How are you feeling now" in demo_chat(["a", "b", "c", "d"], "en")
    # a new stressor mid-conversation is met directly
    assert "POSH" in demo_chat(["so tired", "and the principal humiliated me"], "en")
    assert "वेतन कितने समय से रुका है" in demo_chat(["वेतन नहीं आया"], "hi")


def test_merge_roles():
    m = _merge([{"role": "assistant", "content": "x"}, {"role": "user", "content": "a"}, {"role": "user", "content": "b"}])
    assert m == [{"role": "user", "content": "a\nb"}]


def test_chat_flow_and_journal():
    r = chat("My salary hasn't come for three months", session="sess-flow-01")
    assert r["source"] == "demo" and "How long" in r["reply"]
    r = chat("four months, aided school", session="sess-flow-01")
    assert "District Education Officer" in r["reply"]
    assert chat("I want to end my life", session="sess-flow-01") == {"crisis": True}
    r = chat("I feel trapped, I can't do this anymore", session="sess-flow-02")
    assert r["amber"] and "14416" in r["reply"] and r["source"] == "safety"
    sessions = c.get("/api/sessions", headers=H).json()
    flow = next(s for s in sessions if s["session"] == "sess-flow-01")
    assert flow["preview"].startswith("My salary") and flow["count"] == 5  # crisis turn saves the user message only
    msgs = c.get("/api/sessions/sess-flow-01", headers=H).json()
    assert [m["role"] for m in msgs][:2] == ["user", "assistant"]
    # another device can't see it
    assert c.get("/api/sessions", headers={"X-Device": "someone-else-01"}).json() == []


def test_validation():
    assert c.post("/api/chat", headers=H, json={"session": "s-000001", "text": " "}).status_code == 400
    assert c.post("/api/chat", headers=H, json={"session": "../../x", "text": "hi"}).status_code == 400
    assert c.post("/api/chat", headers={"X-Device": "bad id!"}, json={"session": "s-000001", "text": "hi"}).status_code == 400
    assert c.post("/api/mood", headers=H, json={"mood": "happy"}).status_code == 400
    assert c.post("/api/work", headers=H, json={"kind": "poem", "text": "x"}).status_code == 400
    assert c.get("/api/reminder.ics?time=25:00").status_code == 400


def test_work_templates():
    r = c.post("/api/work", headers=H, json={"kind": "remark", "text": "remark for Aarav um he is good at maths but talks in class"}).json()
    assert r["output"].startswith("Aarav") and " um " not in r["output"]
    for k in ("parent", "lesson", "homework", "leave", "ptm"):
        out = c.post("/api/work", headers=H, json={"kind": k, "text": "fractions on Saturday", "teacher": "Ms. Rao"}).json()["output"]
        assert out and (k == "lesson" or "Ms. Rao" in out), k
    assert len(c.get("/api/work", headers=H).json()) == 6


def test_moods_sample_streak_support():
    d = {"X-Device": "device-mood-0001"}
    w = c.get("/api/moods/week", headers=d).json()
    assert w["sample"] and len(w["bars"]) == 7 and all(b["score"] for b in w["bars"]) and w["streak"] == 0
    w = c.post("/api/mood", headers=d, json={"mood": "overwhelmed"}).json()
    assert not w["sample"] and w["streak"] == 1  # first real check-in replaces the sample week
    assert sum(1 for b in w["bars"] if b["score"]) == 1
    assert not w["support"]


def test_ics_and_delete():
    r = c.get("/api/reminder.ics?time=16:30")
    assert r.status_code == 200 and "RRULE:FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR,SA" in r.text and "T163000" in r.text
    d = {"X-Device": "device-delete-01"}
    c.post("/api/chat", headers=d, json={"session": "sess-del-001", "text": "hello"})
    assert c.get("/api/sessions", headers=d).json()
    c.delete("/api/me", headers=d)
    assert c.get("/api/sessions", headers=d).json() == []


def test_shell_served():
    assert c.get("/").status_code == 200 and "app.js" in c.get("/").text
    assert c.get("/sw.js").status_code == 200 and c.get("/manifest.webmanifest").json()["name"] == "Free Period"
    assert c.get("/api/config").json() == {"ai": "demo", "tts": False, "vision": False}
    assert c.post("/api/tts", json={"text": "hi"}).status_code == 404


def test_chat_stream():
    import json
    r = c.post("/api/chat", headers=H, json={"session": "sess-stream-1", "text": "My salary hasn't come", "stream": True})
    assert "ndjson" in r.headers["content-type"]
    final = json.loads(r.text.strip().splitlines()[-1])  # no AI configured: streams the demo reply as the final line
    assert final["done"] and final["source"] == "demo" and "How long" in final["reply"]
    assert c.get("/api/sessions/sess-stream-1", headers=H).json()[-1]["role"] == "assistant"
    assert chat("I want to end my life", session="sess-stream-1", stream=True) == {"crisis": True}  # safety stays plain JSON


def test_accounts_merge_and_isolation():
    anon = {"X-Device": "device-acct-0001"}
    c.post("/api/mood", headers=anon, json={"mood": "tired"})
    c.post("/api/chat", headers=anon, json={"session": "sess-acct-01", "text": "My salary hasn't come"})
    bad = c.post("/api/auth/signup", headers=anon, json={"email": "not-an-email", "password": "longenough"})
    assert bad.status_code == 400
    assert c.post("/api/auth/signup", headers=anon, json={"email": "a@school.in", "password": "short"}).status_code == 400
    r = c.post("/api/auth/signup", headers=anon, json={"email": "Asha@School.in", "password": "correct horse"}).json()
    auth = {"Authorization": "Bearer " + r["token"]}
    assert r["email"] == "asha@school.in"
    # the browser's anonymous journal moved into the account, and the browser id no longer sees it
    assert [s["session"] for s in c.get("/api/sessions", headers=auth).json()] == ["sess-acct-01"]
    assert c.get("/api/sessions", headers=anon).json() == []
    assert c.post("/api/auth/signup", json={"email": "asha@school.in", "password": "correct horse"}).status_code == 409
    # log in from another browser with the same account; wrong password is rejected
    assert c.post("/api/auth/login", json={"email": "asha@school.in", "password": "wrong pass"}).status_code == 401
    t2 = c.post("/api/auth/login", headers={"X-Device": "device-acct-0002"}, json={"email": "asha@school.in", "password": "correct horse"}).json()["token"]
    auth2 = {"Authorization": "Bearer " + t2}
    assert len(c.get("/api/sessions", headers=auth2).json()) == 1
    # an anonymous browser can't impersonate an account id
    assert c.get("/api/sessions", headers={"X-Device": "user-00000001"}).status_code == 400
    # settings sync, filtered to known keys
    assert c.put("/api/account/prefs", headers=auth, json={"lang": "hi", "rate": 9, "evil": "x"}).json() == {"lang": "hi", "rate": 1.5}
    assert c.get("/api/account", headers=auth2).json()["account"]["prefs"]["lang"] == "hi"
    # logout kills only that token; a dead token is a 401, not a silent fallback to anonymous
    c.post("/api/auth/logout", headers=auth)
    assert c.get("/api/sessions", headers=auth).status_code == 401
    assert c.get("/api/sessions", headers=auth2).status_code == 200
    # deleting the account removes the login too
    c.delete("/api/me", headers=auth2)
    assert c.post("/api/auth/login", json={"email": "asha@school.in", "password": "correct horse"}).status_code == 401


def test_login_throttle():
    c.post("/api/auth/signup", json={"email": "t@school.in", "password": "password123"})
    codes = [c.post("/api/auth/login", json={"email": "t@school.in", "password": "nope-nope"}).status_code for _ in range(6)]
    assert codes[:5] == [401] * 5 and codes[5] == 429


def test_timetable_and_workload():
    from app.workload import summary, clean_timetable, free_periods_today
    dev = {"X-Device": "device-tt-0001"}
    assert c.get("/api/workload", headers=dev).json() == {"timetable": None}
    assert c.put("/api/timetable", headers=dev, json={"periods": 40}).status_code == 400
    grid = {"periods": 8, "minutes": 45, "days": {"Mon": [1] * 5, "Tue": [1] * 5, "Wed": [1] * 5, "Thu": [1] * 8, "Fri": [1] * 5, "Sat": [1, 1, 1]}}
    w = c.put("/api/timetable", headers=dev, json=grid).json()
    assert w["teaching"] == 31 and w["hours"] == 23.2 and w["heaviest"] == "Thu" and w["no_break"] == ["Thu"]
    assert "Thursday" in w["insight"] and "No free period on Thursday" in w["insight"]
    # mood link: lower mood on the heavy day (Thu) than on light days
    tt = clean_timetable(grid)
    s = summary(tt, [("overwhelmed", 3)] * 3 + [("calm", 0), ("okay", 1), ("calm", 2)])
    assert s["linked"] and s["heavy_mood"] == 1 and "heavier days (Thursday)" in s["insight"]
    assert free_periods_today(tt, 5) == [4, 5, 6, 7, 8] and free_periods_today(tt, 6) == []
    # photo reading needs a Claude key
    assert c.post("/api/timetable/photo", headers=dev, json={"image": "data:image/png;base64,AAAA"}).status_code == 404
    c.delete("/api/me", headers=dev)
    assert c.get("/api/workload", headers=dev).json() == {"timetable": None}


def test_sleep_reflection_and_activity():
    dev = {"X-Device": "device-sleep-001"}
    assert c.post("/api/sleep", headers=dev, json={"hours": 3}).status_code == 400
    r = c.post("/api/sleep", headers=dev, json={"hours": 6}).json()
    assert r["today"] == 6 and "few mornings" in r["insight"]
    assert c.post("/api/sleep", headers=dev, json={"hours": 7}).json()["today"] == 7  # same day overwrites
    assert c.post("/api/activity", headers=dev, json={"kind": "hack"}).status_code == 400
    c.post("/api/activity", headers=dev, json={"kind": "ground"})
    c.post("/api/mood", headers=dev, json={"mood": "calm"})
    s = c.get("/api/reflection", headers=dev).json()
    assert s["summary"]["checkins"] == 1 and s["summary"]["resets"] == {"ground": 1} and s["summary"]["sleep"] == 7
    assert any("reset break" in line for line in s["summary"]["lines"])
    saved = c.put("/api/reflection", headers=dev, json={"helped": ["breathing", "nonsense"], "goal": "Leave by 5 on Thursday"}).json()
    assert saved["helped"] == ["breathing"] and c.get("/api/reflection", headers=dev).json()["saved"]["goal"] == "Leave by 5 on Thursday"


def test_sleep_pattern_and_period_times():
    from app.wellbeing import sleep_insight, period_times
    from app.workload import clean_timetable
    tt = clean_timetable({"periods": 6, "minutes": 40, "start": "08:00", "lunch_after": 3, "lunch_minutes": 30,
                          "days": {"Mon": [1] * 3, "Tue": [1] * 3, "Wed": [1] * 3, "Thu": [1] * 6, "Fri": [1] * 3}})
    assert period_times(tt)[2] == (560, 600) and period_times(tt)[3] == (630, 670)  # P4 starts after the 30 min lunch
    rows = [("2026-11-05", 5), ("2026-11-12", 5), ("2026-11-02", 7), ("2026-11-03", 7)]  # Thu (heavy) vs Mon/Tue
    assert "before your heavier school days" in sleep_insight(rows, tt)
    try:
        clean_timetable({"periods": 6, "lunch_after": 9})
        raise AssertionError("lunch after the last period should be rejected")
    except ValueError:
        pass


def test_breaks_calendar():
    dev = {"X-Device": "device-brk-0001"}
    assert c.get("/api/breaks.ics", headers=dev).status_code == 404
    c.put("/api/timetable", headers=dev, json={"periods": 4, "minutes": 45, "start": "09:00", "days": {"Mon": [1, 0, 1, 1]}})
    ics = c.get("/api/breaks.ics", headers=dev).text
    assert ics.count("BEGIN:VEVENT") == 1 and "Period 2 is free" in ics and "T094500" in ics and "BYDAY=MO" in ics


def test_wall_moderation():
    from app.wellbeing import moderate
    assert moderate("call me on 98765 43210")[0] == "reject" and moderate("see www.example.com")[0] == "reject"
    assert moderate("my principal is an idiot")[0] == "reject" and moderate("I want to end my life")[0] == "crisis"
    assert moderate("I can't do this anymore, no way out")[0] == "amber" and moderate("Copy checking took my whole Sunday again")[0] == "ok"
    anon = {"X-Device": "device-wall-001"}
    assert c.post("/api/wall", headers=anon, json={"text": "Long week but we made it"}).status_code == 403
    tok = c.post("/api/auth/signup", json={"email": "wall@school.in", "password": "password123"}).json()["token"]
    me = {"Authorization": "Bearer " + tok}
    assert c.post("/api/wall", headers=me, json={"text": "short"}).status_code == 400
    assert c.post("/api/wall", headers=me, json={"text": "I want to end my life"}).json() == {"posted": False, "crisis": True}
    pid = c.post("/api/wall", headers=me, json={"text": "Copy checking took my whole Sunday again"}).json()["id"]
    posts = c.get("/api/wall", headers=anon).json()
    p = next(x for x in posts if x["id"] == pid)
    assert not p["mine"] and "author" not in p  # anonymous to everyone else
    c.post(f"/api/wall/{pid}/react/metoo", headers=anon)
    assert next(x for x in c.get("/api/wall", headers=anon).json() if x["id"] == pid)["counts"]["metoo"] == 1
    c.post(f"/api/wall/{pid}/react/metoo", headers=anon)  # second tap undoes
    assert next(x for x in c.get("/api/wall", headers=anon).json() if x["id"] == pid)["counts"]["metoo"] == 0
    for i in range(3):
        c.post(f"/api/wall/{pid}/report", headers={"X-Device": f"device-rep-{i:04d}"})
    assert all(x["id"] != pid for x in c.get("/api/wall", headers=anon).json())  # hidden after 3 reports
    for t in ("Second post about marking", "Third post about meetings"):
        c.post("/api/wall", headers=me, json={"text": t})
    assert c.post("/api/wall", headers=me, json={"text": "Fourth post is one too many"}).status_code == 429


def test_fix_the_cause_letters():
    from app.coach import letter_for, work_system
    assert [letter_for(t) for t in ["My salary hasn't come", "BLO duty again", "the principal humiliated me", "so tired"]] == ["salary", "duty", "posh", None]
    assert "[Employee ID]" in work_system("rti", "en", "") and "[Employee ID]" not in work_system("remark", "en", "")
    dev = {"X-Device": "device-letter-01"}
    for kind, must in [("salary", "District Education Officer"), ("rti", "Section 6(1)"), ("duty", "Section 27"),
                       ("posh", "Internal Committee"), ("union", "union")]:
        r = c.post("/api/work", headers=dev, json={"kind": kind, "text": "Salary not paid since August", "lang": "en"}).json()
        assert must in r["output"] and "[Date]" in r["output"], kind
    hi = c.post("/api/work", headers=dev, json={"kind": "duty", "text": "हर दिन सर्वे का काम दिया जा रहा है", "lang": "hi"}).json()["output"]
    assert "धारा 27" in hi
    # the conversation offers the matching letter, in both reply modes
    assert chat("My salary hasn't come for three months", session="sess-letter-1")["letter"] == "salary"
    import json
    r = c.post("/api/chat", headers=H, json={"session": "sess-letter-2", "text": "BLO duty is eating my time", "stream": True})
    assert json.loads(r.text.strip().splitlines()[-1])["letter"] == "duty"
    assert chat("I feel trapped, I can't do this anymore", session="sess-letter-3")["letter"] is None


def test_ai_safety_net_only_gentle(monkeypatch):
    import app.main as m
    from tests.safety_eval import evaluate
    monkeypatch.setattr(m.llm, "risk", lambda t: "high")
    r = chat("I've started writing goodbye letters", session="sess-ai-net-1")
    assert r["amber"] and r["source"] == "safety-ai" and not r["crisis"]  # AI never opens the full-screen alert by itself
    monkeypatch.setattr(m.llm, "risk", lambda t: None)  # no AI / AI failed: rules still work
    assert chat("I want to end my life", session="sess-ai-net-2") == {"crisis": True}
    e = evaluate()  # the tuned rule sets stay clean
    assert not e["missed"] and not e["red_false"]


def test_seed_demo_account(monkeypatch):
    import sys
    from scripts import seed_demo
    monkeypatch.setattr(sys, "argv", ["seed_demo", "--email", "seed@example.test", "--password", "demo-pass-123"])
    seed_demo.main()
    seed_demo.main()  # running again replaces, never duplicates
    tok = c.post("/api/auth/login", json={"email": "seed@example.test", "password": "demo-pass-123"}).json()["token"]
    h = {"Authorization": "Bearer " + tok}
    w = c.get("/api/workload", headers=h).json()
    assert w["teaching"] == 35 and w["heaviest"] == "Thu" and w["no_break"] == ["Thu"]
    assert c.get("/api/moods/week", headers=h).json()["sample"] is False
    assert len(c.get("/api/sessions", headers=h).json()) <= 2


def test_ai_concern_keeps_reply(monkeypatch):
    import app.main as m
    monkeypatch.setattr(m.llm, "risk", lambda t: "concern")
    r = chat("Survey duty again and no salary for three months, I'm exhausted", session="sess-care-1")
    assert r["care"] and not r["amber"] and r["source"] == "demo" and r["letter"] == "duty"  # real help still comes
