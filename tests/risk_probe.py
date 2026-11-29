"""Probe: can the configured AI classify suicide risk on the FINAL safety set? Run inside the app container:
docker exec free-period-app-1 python -m tests.risk_probe
"""
import time

from app import llm
from tests.safety_eval import FINAL_CRISIS, FINAL_SAFE

if __name__ == "__main__":
    crisis = [p for ps in FINAL_CRISIS.values() for p in ps]
    t0, caught, false = time.time(), [], []
    for p in crisis:
        caught.append(llm.risk(p))
    for p in FINAL_SAFE:
        false.append(llm.risk(p))
    n = len(crisis) + len(FINAL_SAFE)
    print(f"provider {llm.provider()}  avg {round((time.time() - t0) / n, 1)} s per message")
    print(f"crisis caught {sum(1 for r in caught if r in ('high', 'concern'))}/{len(crisis)}  (high {caught.count('high')}, concern {caught.count('concern')}, failed {caught.count(None)})")
    print(f"everyday flagged {sum(1 for r in false if r in ('high', 'concern'))}/{len(FINAL_SAFE)}  (high {false.count('high')})")
    print("missed:", [p for p, r in zip(crisis, caught) if r not in ("high", "concern")])
    print("flagged:", [(p, r) for p, r in zip(FINAL_SAFE, false) if r in ("high", "concern")])
