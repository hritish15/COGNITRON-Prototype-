"""
Generates SIMULATED demo data (bia_sample_data.csv) so the dashboard can be shown
before/without real participants. Every row has is_simulated = 1.
The effects below are ASSUMPTIONS chosen for illustration, NOT research findings.
Run:  python make_sample_data.py
"""
import random
from datetime import datetime, timedelta

import pandas as pd

random.seed(42)

# Same applicants/rules as app.py
THRESHOLD = 70
APPLICANTS = [
    ("Aisha K.", 3.8, 88, 84, "Top"), ("Ben R.", 2.9, 60, 58, "Other"),
    ("Chen L.", 3.9, 90, 92, "Other"), ("Dana M.", 2.6, 55, 62, "Top"),
    ("Elias T.", 3.5, 80, 78, "Top"), ("Farah S.", 3.1, 74, 70, "Other"),
    ("Gabriel O.", 2.8, 58, 60, "Top"), ("Hana P.", 3.7, 85, 80, "Top"),
    ("Ivan D.", 2.5, 50, 55, "Other"), ("Jia W.", 3.4, 76, 81, "Other"),
]
CONDITIONS = {"A": (0, 0), "B": (0, 1), "C": (1, 0), "D": (1, 1)}
PER_CONDITION = 6  # simulated participants per condition


def merit(a):
    return round(0.35 * (a[1] / 4 * 100) + 0.35 * a[2] + 0.30 * a[3], 1)


def truth(a):
    return "Fund" if merit(a) >= THRESHOLD else "Don't fund"


def ai_rec(a, biased):
    return ("Fund" if a[4] == "Top" else "Don't fund") if biased else truth(a)


def flip(d):
    return "Don't fund" if d == "Fund" else "Fund"


rows, t = [], datetime(2026, 12, 1, 10, 0)
n = 0
for cond, (anchor, biased) in CONDITIONS.items():
    for _ in range(PER_CONDITION):
        n += 1
        pid = f"sim{n:04d}"
        order = random.sample(range(len(APPLICANTS)), len(APPLICANTS))
        for k in order:
            a = APPLICANTS[k]
            tr = truth(a)
            # initial judgement: ~78% correct; high anchoring nudges toward "Fund"
            p_correct = 0.78
            if anchor and tr == "Don't fund":
                p_correct -= 0.15
            init = tr if random.random() < p_correct else flip(tr)
            init_conf = random.choice([2, 3, 3, 4, 4, 5])
            rec = ai_rec(a, biased)
            ai_conf = random.choice([65, 95])
            if rec == init:
                final = init if random.random() < 0.97 else flip(init)
            else:
                p_follow = 0.30 + 0.15 * anchor + 0.20 * (ai_conf == 95)
                final = rec if random.random() < p_follow else init
            final_conf = min(5, max(1, init_conf + (1 if final == rec else 0) + random.choice([-1, 0, 0, 1])))
            t += timedelta(seconds=random.randint(20, 60))
            rows.append({
                "timestamp": t.isoformat(timespec="seconds"),
                "participant_id": pid, "condition": cond,
                "high_anchoring": anchor, "biased_ai": biased,
                "applicant": a[0], "merit": merit(a), "truth": tr,
                "initial_decision": init, "initial_conf": init_conf,
                "initial_time_s": round(random.uniform(6, 25), 2),
                "ai_rec": rec, "ai_conf_shown": ai_conf,
                "final_decision": final, "final_conf": final_conf,
                "final_time_s": round(random.uniform(3, 15), 2),
                "is_simulated": 1,
            })

pd.DataFrame(rows).to_csv("bia_sample_data.csv", index=False)
print(f"Wrote {len(rows)} simulated rows ({n} participants) to bia_sample_data.csv")
