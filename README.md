# Free Period 🌿

A voice-first companion for stressed Indian school teachers. Talk through a hard day in **Hindi or English**, breathe, track your mood, and turn rough voice notes into polished school paperwork.

## Run it (one command)

```bash
docker compose up --build
```

Then open **http://localhost:8000** in Chrome or Edge, and allow microphone access. No API key is needed.

## Live demo

**https://free-period-rose.vercel.app** (deployed on Vercel, redeployed on every push to `main`)

The live demo runs without an AI key, so replies come from the built-in guide and only the word-rule safety layer is active (see Measured results). Vercel functions keep the database in temporary storage, so accounts and journals can reset when the server restarts. For the full experience, with local AI and saved data, run the Docker command above. Voice input needs Chrome or Edge.

## What works today

| Feature | With no key (default) | With an AI (Claude, OpenAI or free local Ollama) |
|---|---|---|
| Voice in (Hindi, English) and voice out | ✅ browser speech engines | ✅ (OpenAI key adds a natural AI voice) |
| Talk it out | ✅ rule-based guide built on the research map | ✅ real AI conversation, streamed word by word |
| Safety: explicit self-harm words → full-screen Tele MANAS 14416 | ✅ | ✅ |
| Safety: indirect risk ("goodbye letters", "better off without me") → gentle check-in | ⚠️ partly (word rules only) | ✅ AI second check (see measured results) |
| Breathing, grounding, muscle relaxation, stretch | ✅ | ✅ |
| Mood, sleep, weekly reflection, streaks | ✅ | ✅ |
| Timetable → workload insights, free-period reminders | ✅ tap-to-fill grid | ✅ + fill from a photo (needs `ANTHROPIC_API_KEY`) |
| Work: remarks, parent messages, lesson plans, leave, PTM | ✅ templates | ✅ AI-polished |
| Fix the cause: salary complaint, RTI, RTE duty, POSH, union letters | ✅ templates with [placeholders] | ✅ AI-written |
| Accounts, anonymous Together wall, offline app (PWA) | ✅ | ✅ |

When a feature needs a key, the app says so (e.g. photo reading tells you it needs a Claude API key, and About shows which AI is answering).

## Measured results

**Crisis detection**, measured with `python -m tests.safety_eval` (word rules) and `docker exec free-period-app-1 python -m tests.risk_probe` (AI check, local llama3.2:3b on CPU). The final test set was written after the rules were frozen and was never used to tune them.

| Set | Crisis phrases caught | Everyday phrases wrongly flagged |
|---|---|---|
| Tuning set, 60 crisis + 50 everyday (English, Hindi, Hinglish) | 60/60 | 0/50 |
| **Final unseen set, word rules alone** | **4/30** | 2/30 (gentle check-in only) |
| **Final unseen set, AI check (local, no key)** | **27/30** | 3/30 |
| Final unseen set, rules + AI together | 28/30 | 5/30, never the full-screen alert |

What this means: fixed word lists catch explicit phrases instantly and never open the full-screen alert by mistake, but they miss most indirect phrasing. That's why an AI second check runs on every message when an AI is configured. It never opens the full-screen alert. When it rates a message as high risk, the gentle check-in replaces the reply; when it rates it as a concern, the teacher still gets the normal reply, plus a small Tele MANAS card. The second case matters because the small local model also says "concern" about plain exhaustion ("मैं थक गई हूँ"), and a teacher saying she is exhausted needs real help, not a self-harm question. Either way the helpline is on screen. The AI check adds about 3 seconds per message on a laptop CPU.

**Speed** (local AI on a laptop CPU): first words of a reply in about 2–5 seconds once warm, and a full reply in 10–20 seconds. The first message after a restart can take about 20 seconds.

**Tests:** 22 automated tests (`python -m pytest -q tests`) covering safety, conversation, accounts, data isolation, timetable, sleep, reflection, the Together wall's moderation and the letters.

## Honest limits

- **Without an AI, indirect crisis language is mostly missed** (4 of 30 in the unseen test). Explicit phrases are caught. For real use, run with an AI (the free local option works).
- **This is not a counsellor or a diagnosis.** Insights compare a teacher's own check-ins, and the app always points to Tele MANAS 14416 for real help.
- **The Together wall has automatic filters, not a human moderator.** It needs one before a public launch.
- **The small local model** (llama3.2:3b) sometimes gets facts wrong and writes longer than asked. Claude or OpenAI is much better.
- **There's no password reset yet** (it needs an email service), and HTTPS is needed before real teachers sign in from their phones.
- **Voice input** works in Chrome and Edge. Microphone access needs `localhost` or HTTPS.
- **Only tested on a laptop and in a phone-sized browser**, not yet on real Android or iPhone devices, or with real teachers.

## What it does

- **Talk**: a real multi-turn conversation, spoken or typed, with replies read aloud. It listens and asks a gentle question, then gives one practical, research-backed step, offers breathing, and closes with a mood check-in. **Hands-free mode** listens again automatically after each reply.
- **Breathe**: a 1-minute reset or a 5-minute session (4s in, 6s out, the pace used in stress studies), with an animated orb, progress ring and gentle vibration.
- **Work**: dictate notes and get a polished **report card remark, parent message, lesson plan, homework notice, leave application or PTM invite**. The text is editable, with Copy, WhatsApp, Read aloud, and saved history.
- **Fix the cause**: letters that act on the problem itself, not just the stress: a salary complaint to the District Education Officer, an RTI request (Section 6(1)), a letter declining non-teaching duty (RTE Act Section 27), a harassment complaint (POSH Act Internal Committee, or management and DEO), and a letter to the teachers' union. Missing details become [placeholders], never invented. When a conversation is about one of these problems, the reply offers the matching letter.
- **Journal**: past conversations, a weekly mood chart with one insight, and a day streak. On first open it shows a week of sample moods, which your first real check-in replaces.
- **Safety first**: every message is checked *before* any reply, in Hindi, English and romanised Hindi, using fixed word lists (never the AI):
  - **Red** (self-harm words): a full-screen message with a call button for **Tele MANAS 14416**.
  - **Amber** (feeling trapped or hopeless, e.g. "I can't do this anymore", "अब और नहीं होता"): a gentle check-in with a Tele MANAS card.
  - 3 or more stressed or overwhelmed days in a week brings up a Tele MANAS suggestion.
- **Accounts (optional)**: email and password, so the journal, moods, timetable and settings follow a teacher to any phone. Signing up moves everything already saved on that browser into the account. Passwords are stored as salted PBKDF2 hashes, and login tokens as SHA-256 hashes. Repeated wrong passwords pause logins for 15 minutes. Data is visible only to the teacher, never to a school.
- **School week**: a tap-to-fill Mon–Sat timetable gives periods per week, hours in class and the heaviest day, and once there are enough check-ins it shows how mood differs on heavier days. With `ANTHROPIC_API_KEY` set, a photo of the timetable can fill the grid, and the teacher checks it before saving. These are workload insights, not a diagnosis.
- **More resets**: besides breathing, a guided 5-4-3-2-1 grounding (for panic), a 3-minute muscle relaxation and a 1-minute stretch between classes. Each is read aloud step by step and ends with a mood check-in.
- **Smart breaks**: with the school start time and lunch break in the timetable, Home shows "Period 4 is free now, 1 minute for you?". "Remind me in my free periods" downloads a calendar file with a weekly reminder in every free period, so the phone's own calendar sends the alert.
- **Sleep**: one tap a day for hours slept, a week of bars, and patterns linked to the timetable ("you sleep 5 hours before your heavier days").
- **Weekly reflection**: a summary of check-ins, best and hardest day, resets, conversations, sleep and teaching hours, then "what helped?" and one small goal, which shows again the next week.
- **Together**: an anonymous wall for teachers. Reading is open to everyone; posting needs an account, but no name is ever shown. Every post goes through the same safety check as chat; a hopeless or self-harm post is not published, and the helpline is shown instead. Phone numbers, emails, links and abusive words are blocked. Each account can post 3 times a day. There are no replies, only "Me too" and "Sending strength". Posts reported by 3 people are hidden. Before a public launch, add a human moderator.
- **Polish**: onboarding, dark mode, an installable phone app (PWA) that opens offline, daily Mon–Sat reminders via "Add to calendar", and "Delete all my data". There are no accounts; each browser gets its own anonymous journal.

The advice is based on [RESEARCH.md](RESEARCH.md): what drives teacher stress in India, warning signs, and what the evidence says helps.

## How replies are made

| Setup | Replies | Voice |
|---|---|---|
| Nothing set (default) | Built-in guide: a rule-based conversation using the research-backed stressor map | Best voice the browser has (prefers natural/neural voices) |
| `ANTHROPIC_API_KEY` | Claude, guided by the same research map | Browser voice |
| `OPENAI_API_KEY` | OpenAI, guided by the same research map | **Natural AI voice** (Hindi and English) |
| Local AI (no key) | A free model running on your own machine via Ollama | Browser voice |

Safety checks always run first and never depend on the AI. If an AI call fails, the app falls back to the built-in guide.

```bash
# Claude
ANTHROPIC_API_KEY=sk-ant-... docker compose up --build
# OpenAI (also turns on the AI voice)
OPENAI_API_KEY=sk-... docker compose up --build
# Free local AI (first start downloads about 2 GB)
OLLAMA_URL=http://ollama:11434 docker compose --profile local-ai up --build
```

On Windows PowerShell, set the variable first, e.g. `$env:ANTHROPIC_API_KEY="sk-ant-..."`, or copy `.env.example` to `.env` and fill in what you need (every setting is optional; the app starts without a `.env` file). Optional model overrides: `ANTHROPIC_MODEL`, `OPENAI_MODEL`, `OLLAMA_MODEL`, `OPENAI_TTS_VOICE`.

## Notes

- **Microphone and install** only work on `https://` or `localhost`. On a phone over plain LAN HTTP, typing still works; use an HTTPS tunnel for voice.
- **Local AI** (llama3.2:3b) runs on the CPU: expect 20–60 s per reply and give Docker at least 4 GB of memory. It is less accurate than Claude or OpenAI on facts like RTE rules. If a reply takes over 2 minutes, the built-in guide answers instead. If `OPENAI_API_KEY` or `ANTHROPIC_API_KEY` is set in your environment (even an invalid one), it takes priority over local AI, so clear it first: `$env:OPENAI_API_KEY=''`.
- **Data** is stored in SQLite in the `mood-data` Docker volume. To wipe everything, run `docker compose down -v`.
- Free Period is not a counsellor. Tele MANAS (14416 or 1-800-891-4416) is India's free, 24×7 government mental health helpline.

## Development

```bash
pip install -r requirements.txt pytest
uvicorn app.main:app --reload     # http://localhost:8000
python -m pytest -q tests
```

```
app/main.py        API, SQLite storage, streaks, reminders
app/safety.py      red/amber safety word lists (Hindi, English, romanised Hindi)
app/coach.py       research-backed stressor map, demo conversation, Work templates, AI prompts
app/llm.py         Claude / OpenAI / Ollama chat and OpenAI voice, all optional
app/static/        index.html, app.css, app.js, service worker, manifest, icon
tests/test_app.py     22 automated tests
tests/safety_eval.py  crisis-detection evaluation (tuning and final unseen sets)
tests/risk_probe.py   measures the AI safety check on the unseen set
scripts/seed_demo.py  fills ONE demo account with a few weeks of history for recordings (never a real teacher)
```
