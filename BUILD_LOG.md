# Build log

Free Period was built in one long session with an AI coding agent (Claude Code). These are the prompts that drove it, in order, lightly trimmed. Each line says what was built in response and what was learned.

| # | Prompt (what the builder asked for) | What happened |
|---|---|---|
| 1 | The original spec: a voice-first app for stressed Indian school teachers. FastAPI and a single page, one-command Docker, works without API keys, Hindi and English speech, Reset with 60-second breathing, Work with remarks, parent messages and lesson plans, safety words before any reply leading to Tele MANAS 14416, mood tracking with a weekly chart, a calm design, and a README. | First version built and run in Docker. |
| 2 | "Yes, verify Docker" | Started Docker and verified the one-command start. |
| 3 | "Research everything and every news on teacher mental stress and teachers who have taken their lives… why… analyse their sentiments and then give them advice that is data-backed, logical and helpful." | [RESEARCH.md](RESEARCH.md): stressors (unpaid salary, non-teaching duty, contract insecurity, harassment, isolation), warning signs, and what helps. Follows safe-messaging guidelines: no names, methods or places. |
| 4 | "How does our model work… do we have a model and train it with our data?" | Explained: no model is trained; research-backed rules plus an AI guided by instructions. |
| 5 | "Yes, build it into the app" | Stressor map with practical steps (RTE Section 27, DEO, POSH Internal Committee), amber "hopelessness" safety tier, 5-minute breathing. |
| 6 | "Very rubbish and basic app" → chose: real AI conversation, premium design, more features, better voice | Full rebuild: multi-turn AI chat (Claude, OpenAI or local Ollama), journal, six Work templates, onboarding, dark mode, offline app, voice picker, hands-free mode. |
| 7 | "Set up free local AI" | Ollama with llama3.2:3b. Fixed a startup race and a memory limit (4 GB Docker). |
| 8 | "Make it faster" | Measured where the time went. Streamed replies word by word, voice per sentence, prompt-prefix caching and model warm-up: first words went from 27–38 s to 2–5 s. |
| 9 | Design brief: calm, warm, premium; teal and sage; Poppins and Inter; pill tabs; big central mic; breathing circle; emoji moods; rounded chart; Home, Mood, About | Redesign. Found and fixed a sticky-dock bug, stale cached files and an overflowing mood label. |
| 10 | "Add Hindi labels under each English button" | Bilingual labels on every text button. |
| 11 | "Add a loading animation while the AI is replying" | Breathing orb with rotating status lines, streaming cursor, Work skeleton. |
| 12 | "How is it working?" | Architecture walkthrough. |
| 13 | "We should make login for teachers… upload a picture of their weekly periods… get their working hours and evaluate their mental state" → chose: email and password, a grid plus photo when a Claude key is set, data visible only to the teacher | Accounts (hashed passwords, expiring tokens, throttling, anonymous data merged on sign-up), timetable, and workload-to-mood insights. Framed as insight, never diagnosis. |
| 14 | "What else could we add to support teachers' mental health?" | Ranked ideas based on the evidence. |
| 15 | Smart breaks, sleep check, grounding, muscle relaxation, stretch, weekly reflection, peer support | All built. Peer wall with safeguards: posting needs an account, safety-screened posts, no contact details or links, no replies, report-to-hide, 3 posts a day. |
| 16 | "Add the fix the cause letter drafts too" | Salary complaint, RTI, RTE duty refusal, POSH complaint and union letter, offered from the conversation. |
| 17 | "Are we ready for this?" (the submission form) | Gap check, then the GitHub repo, verified from a fresh clone. |
| 18 | Pasted notes on what strong entries do: keyless start, measured results, honest limits | Built a crisis-detection evaluation. **Found the word rules caught only 4 of 30 unseen crisis phrases.** Added an AI second check: 27 of 30 on the unseen set. The AI may only trigger the gentle check-in, never the full-screen alert. Results and limits are in the README. |

## Things the measurements changed

- **Speed:** the slow part was writing tokens, not reading the prompt. Streaming plus prompt caching fixed how slow it felt.
- **Safety:** a 60/60 score on phrases we tuned against meant nothing. On a fresh set the rules missed most indirect phrasing. Measuring on unseen data is now part of the test suite (`tests/safety_eval.py`), and the README reports the honest number.
