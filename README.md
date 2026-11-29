# Free Period 🌿

A voice-first companion for stressed Indian school teachers. Talk through a hard day in **Hindi or English**, breathe, track your mood, and turn rough voice notes into polished school paperwork.

## Run it (one command)

```bash
docker compose up --build
```

Then open **http://localhost:8000** in Chrome or Edge, and allow microphone access. No API key is needed.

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

On Windows PowerShell, set the variable first, e.g. `$env:ANTHROPIC_API_KEY="sk-ant-..."`, or put it in a `.env` file next to `docker-compose.yml`. Optional model overrides: `ANTHROPIC_MODEL`, `OPENAI_MODEL`, `OLLAMA_MODEL`, `OPENAI_TTS_VOICE`.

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
tests/test_app.py  safety, conversation, API and data checks
```
