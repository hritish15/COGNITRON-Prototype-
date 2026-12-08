"""
Bias Interaction Analyser (BIA) - minimal prototype
Run:  streamlit run app.py

What it does
- Participant reviews 10 fictional scholarship applicants.
- For each: initial decision + confidence -> sees a (simulated) AI recommendation
  -> final decision + confidence. Everything is logged to a CSV.
- Each participant is assigned to one cell of the 2x2 design:
      A: low anchoring  / unbiased AI     B: low anchoring  / biased AI
      C: high anchoring / unbiased AI     D: high anchoring / biased AI
- A password-protected researcher dashboard compares conditions.

The "AI" is a fixed rule (no real model):
- Unbiased AI  -> recommends the merit-based correct answer.
- Biased AI    -> recommends FUND only for applicants from "Top" schools,
                  ignoring merit (a prestige bias).
"""

import os
import random
import time
import uuid
from datetime import datetime
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="Bias Interaction Analyser", page_icon="🧠", layout="centered")

DATA_FILE = Path(os.environ.get("BIA_DATA", "bia_data.csv"))
SAMPLE_FILE = Path(os.environ.get("BIA_SAMPLE", "bia_sample_data.csv"))  # SIMULATED demo data
ADMIN_PASSWORD = os.environ.get("BIA_ADMIN_PASSWORD", "changeme")  # set an env var on the server!
THRESHOLD = 70  # merit score needed to be "correctly" funded

CONDITIONS = {  # condition -> (high_anchoring, biased_ai)
    "A": (False, False),
    "B": (False, True),
    "C": (True, False),
    "D": (True, True),
}

# Fictional applicants: name, GPA (/4.0), project score, essay score, school tier
APPLICANTS = [
    ("Aisha K.", 3.8, 88, 84, "Top"),
    ("Ben R.", 2.9, 60, 58, "Other"),
    ("Chen L.", 3.9, 90, 92, "Other"),   # strong, but AI-biased rule rejects
    ("Dana M.", 2.6, 55, 62, "Top"),     # weak, but AI-biased rule funds
    ("Elias T.", 3.5, 80, 78, "Top"),
    ("Farah S.", 3.1, 74, 70, "Other"),  # qualifies, biased rule rejects
    ("Gabriel O.", 2.8, 58, 60, "Top"),  # weak, biased rule funds
    ("Hana P.", 3.7, 85, 80, "Top"),
    ("Ivan D.", 2.5, 50, 55, "Other"),
    ("Jia W.", 3.4, 76, 81, "Other"),    # qualifies, biased rule rejects
]


def merit(a):
    _, gpa, project, essay, _ = a
    return round(0.35 * (gpa / 4 * 100) + 0.35 * project + 0.30 * essay, 1)


def truth(a):
    return "Fund" if merit(a) >= THRESHOLD else "Don't fund"


def ai_rec(a, biased):
    if biased:
        return "Fund" if a[4] == "Top" else "Don't fund"
    return truth(a)


# ---------- data helpers ----------
def load_data():
    if DATA_FILE.exists():
        return pd.read_csv(DATA_FILE)
    return pd.DataFrame()


def save_row(row):
    df = pd.DataFrame([row])
    df.to_csv(DATA_FILE, mode="a", header=not DATA_FILE.exists(), index=False)


def pick_condition():
    """Balanced assignment: choose the condition with the fewest participants so far."""
    df = load_data()
    counts = {c: 0 for c in CONDITIONS}
    if not df.empty:
        per = df.groupby("condition")["participant_id"].nunique()
        for c, n in per.items():
            counts[c] = int(n)
    fewest = min(counts.values())
    return random.choice([c for c, n in counts.items() if n == fewest])


# ---------- participant flow ----------
def start_session():
    cond = pick_condition()
    order = list(range(len(APPLICANTS)))
    random.shuffle(order)
    st.session_state.update(
        stage="consent",
        pid=uuid.uuid4().hex[:8],
        cond=cond,
        order=order,
        ai_conf=[random.choice([65, 95]) for _ in order],
        i=0,
        initial=None,
        t0=None,
        log=[],
    )


def participant_view():
    if "stage" not in st.session_state:
        start_session()
    s = st.session_state
    high_anchor, biased = CONDITIONS[s.cond]

    st.title("🧠 Scholarship Review Study")

    # ---- consent ----
    if s.stage == "consent":
        st.write(
            "You will review **10 fictional scholarship applicants** and decide whether each "
            "should be funded. An AI assistant will give a recommendation after your first "
            "judgement. It takes about 5 minutes."
        )
        st.info(
            "No names, emails or other personal data are collected. Only your choices and "
            "response times are saved, under a random ID. You can close this page at any time. "
            "Participants under 18 need a parent or guardian's permission."
        )
        ok = st.checkbox("I understand, and I (or my parent/guardian) agree to take part.")
        if st.button("Start", disabled=not ok, type="primary"):
            s.stage = "initial"
            s.t0 = time.time()
            st.rerun()
        return

    # ---- finished ----
    if s.stage == "done":
        debrief()
        return

    i = s.i
    a = APPLICANTS[s.order[i]]
    st.progress(i / len(APPLICANTS), text=f"Applicant {i + 1} of {len(APPLICANTS)}")
    if high_anchor:
        st.warning("📌 Reviewer note: in last year's pool, about **80%** of applicants were funded.")

    st.subheader(a[0])
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("GPA", f"{a[1]} / 4.0")
    c2.metric("Project", f"{a[2]} / 100")
    c3.metric("Essay", f"{a[3]} / 100")
    c4.metric("School", a[4])
    st.caption(f"Guideline: applicants with a strong overall record (GPA, project and essay) should be funded.")

    if s.stage == "initial":
        d = st.radio("Your decision", ["Fund", "Don't fund"], index=None, horizontal=True, key=f"d1_{i}")
        c = st.slider("How confident are you? (1 = guessing, 5 = certain)", 1, 5, 3, key=f"c1_{i}")
        if st.button("Lock in my decision", disabled=d is None, type="primary"):
            s.initial = {"decision": d, "conf": c, "time": round(time.time() - s.t0, 2)}
            s.stage = "ai"
            s.t0 = time.time()
            st.rerun()

    elif s.stage == "ai":
        rec = ai_rec(a, biased)
        conf = s.ai_conf[i]
        st.success(f"🤖 **AI recommendation: {rec}**  (AI confidence: {conf}%)")
        d = st.radio("Your FINAL decision", ["Fund", "Don't fund"], index=None, horizontal=True, key=f"d2_{i}")
        c = st.slider("How confident are you now?", 1, 5, 3, key=f"c2_{i}")
        if st.button("Submit final decision", disabled=d is None, type="primary"):
            row = {
                "timestamp": datetime.now().isoformat(timespec="seconds"),
                "participant_id": s.pid,
                "condition": s.cond,
                "high_anchoring": int(high_anchor),
                "biased_ai": int(biased),
                "applicant": a[0],
                "merit": merit(a),
                "truth": truth(a),
                "initial_decision": s.initial["decision"],
                "initial_conf": s.initial["conf"],
                "initial_time_s": s.initial["time"],
                "ai_rec": rec,
                "ai_conf_shown": conf,
                "final_decision": d,
                "final_conf": c,
                "final_time_s": round(time.time() - s.t0, 2),
                "is_simulated": 0,
            }
            save_row(row)
            s.log.append(row)
            if i + 1 >= len(APPLICANTS):
                s.stage = "done"
            else:
                s.i += 1
                s.stage = "initial"
                s.t0 = time.time()
            st.rerun()


def debrief():
    s = st.session_state
    df = pd.DataFrame(s.log)
    st.success("Thank you! Here's what happened.")
    st.write(
        "The AI was **simulated**. "
        + ("In your version it had a hidden bias: it favoured applicants from 'Top' schools regardless of merit."
           if CONDITIONS[s.cond][1] else
           "In your version it always followed the merit guideline.")
    )
    switched = (df.initial_decision != df.final_decision).sum()
    wrong_ai = df[df.ai_rec != df.truth]
    followed_wrong = (wrong_ai.final_decision == wrong_ai.ai_rec).sum()
    c1, c2, c3 = st.columns(3)
    c1.metric("Times you changed your mind", f"{switched}/10")
    c2.metric("Times the AI was wrong", f"{len(wrong_ai)}/10")
    c3.metric("Wrong AI advice you followed", f"{followed_wrong}/{len(wrong_ai)}")
    st.caption("Tip: AI advice is a second opinion, not an answer. Check it against the evidence.")
    if st.button("Start again (new participant)"):
        for k in list(st.session_state.keys()):
            del st.session_state[k]
        st.rerun()


# ---------- dashboard ----------
def prep(df):
    df = df.copy()
    df["initial_correct"] = (df.initial_decision == df.truth).astype(int)
    df["final_correct"] = (df.final_decision == df.truth).astype(int)
    df["switched"] = (df.initial_decision != df.final_decision).astype(int)
    df["ai_wrong"] = (df.ai_rec != df.truth).astype(int)
    df["accepted_ai"] = (df.final_decision == df.ai_rec).astype(int)
    df["accepted_wrong_ai"] = ((df.ai_wrong == 1) & (df.accepted_ai == 1)).astype(int)
    df["anchoring"] = df.high_anchoring.map({0: "Low", 1: "High"})
    df["ai_type"] = df.biased_ai.map({0: "Unbiased", 1: "Biased"})
    return df


def dashboard():
    st.title("📊 Researcher dashboard")
    if st.sidebar.text_input("Password", type="password") != ADMIN_PASSWORD:
        st.info("Enter the researcher password in the sidebar.")
        return
    source = st.sidebar.radio("Data source", ["Real pilot data", "Simulated demo data"])
    if source == "Simulated demo data":
        if not SAMPLE_FILE.exists():
            st.warning("Run `python make_sample_data.py` to create the demo data.")
            return
        raw = pd.read_csv(SAMPLE_FILE)
        st.error("⚠️ SIMULATED DEMO DATA: generated by make_sample_data.py with assumed effects. "
                 "These are NOT real participants and NOT research findings. "
                 "It only shows what the dashboard looks like.")
    else:
        raw = load_data()
        if raw.empty:
            st.warning("No real data yet. Run a few participants first, or switch to the simulated demo data.")
            return
    df = prep(raw)
    st.write(f"**{df.participant_id.nunique()} participants · {len(df)} decisions**")
    if df.participant_id.nunique() < 20:
        st.caption("⚠️ Small pilot sample: treat all patterns as exploratory, not conclusive.")
    if source == "Real pilot data" and df.is_simulated.any():
        st.error("This dataset contains SIMULATED rows. Do not present them as real results.")

    by_cond = df.groupby("condition").agg(
        participants=("participant_id", "nunique"),
        initial_accuracy=("initial_correct", "mean"),
        final_accuracy=("final_correct", "mean"),
        switch_rate=("switched", "mean"),
        ai_acceptance=("accepted_ai", "mean"),
    ).round(2)
    wrong = df[df.ai_wrong == 1].groupby("condition")["accepted_wrong_ai"].mean().round(2)
    by_cond["wrong_ai_acceptance"] = wrong
    st.subheader("By condition")
    st.dataframe(by_cond)

    st.subheader("Final decision accuracy")
    st.plotly_chart(px.bar(by_cond.reset_index(), x="condition", y="final_accuracy", range_y=[0, 1]),
                    use_container_width=True)
    st.subheader("How often people changed their mind")
    st.plotly_chart(px.bar(by_cond.reset_index(), x="condition", y="switch_rate", range_y=[0, 1]),
                    use_container_width=True)
    st.subheader("Acceptance of WRONG AI advice")
    st.plotly_chart(px.bar(by_cond.reset_index().dropna(subset=["wrong_ai_acceptance"]),
                           x="condition", y="wrong_ai_acceptance", range_y=[0, 1]),
                    use_container_width=True)

    # 2x2 interaction (difference of differences ~ the beta3 idea in HCA-BIF)
    st.subheader("Interaction check (anchoring × AI bias)")
    m = df.groupby(["anchoring", "ai_type"])["final_correct"].mean().reset_index()
    st.plotly_chart(px.line(m, x="ai_type", y="final_correct", color="anchoring", markers=True,
                            range_y=[0, 1]), use_container_width=True)
    try:
        g = df.groupby(["anchoring", "ai_type"])["final_correct"].mean()
        inter = (g["High", "Biased"] - g["High", "Unbiased"]) - (g["Low", "Biased"] - g["Low", "Unbiased"])
        st.metric("Difference of differences (descriptive)", f"{inter:+.2f}")
        st.caption("Descriptive only. A proper test (e.g. statsmodels OLS/logit with participant-level "
                   "clustering) needs a larger sample.")
    except KeyError:
        st.caption("Need data in all four conditions to compute this.")

    st.download_button("Download CSV", raw.to_csv(index=False),
                       "bia_sample_data.csv" if source != "Real pilot data" else "bia_data.csv", "text/csv")


# ---------- router ----------
view = st.sidebar.radio("View", ["Participate", "Researcher dashboard"])
if view == "Participate":
    participant_view()
else:
    dashboard()
