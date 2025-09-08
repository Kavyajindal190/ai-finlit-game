import os, json, random
import streamlit as st
import plotly.graph_objects as go

from engine import storage
from engine.rules import (
    simulate_credit_card_revolve, simulate_sip,
    emergency_fund_gap, score_adjustments
)

st.set_page_config(page_title="AI Financial Literacy Game", layout="wide")

# ---------- helpers ----------
def start_session():
    storage.init_db()
    sid = storage.create_session(difficulty="medium")
    st.session_state.session_id = sid
    st.session_state.turn_index = 0
    st.session_state.scores = {"wealth": 40, "risk": 60, "literacy": 35}
    st.session_state.history = []  # keep last scenarios
    st.session_state.seeds = load_seed_scenarios()
    st.session_state.scenario = pick_next_scenario(st.session_state.scores, st.session_state.history, st.session_state.seeds)
    st.success(f"Session started (id: {sid})")


def generate_scenario():
    # MVP: simple static scenario (swap with LLM later)
    return {
        "title": "First Salary & Credit Card Offer",
        "concept": "credit_apr",
        "narrative": "You earn ₹30,000/month. A bank offers a card (42% APR) and a phone on 12-month EMI.",
        "context": {"salary_monthly": 30000, "fixed_expenses_monthly": 18000, "savings": 6000},
        "choices": [
            {"id": "A", "text": "Buy phone on EMI; pay only minimum due"},
            {"id": "B", "text": "Buy on EMI; set full-balance auto-pay"},
            {"id": "C", "text": "Skip EMI; start ₹2000/month SIP"}
        ],
        "rubric": "Penalize revolving; reward full payment and investing discipline.",
        "difficulty": "medium",
    }

def plot_timeline(points):
    if not points:
        return
    months = list(range(1, len(points)+1))
    balances = [p["balance"] for p in points]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=months, y=balances, mode="lines+markers", name="Balance"))
    fig.update_layout(height=280, margin=dict(l=10, r=10, t=30, b=10),
                      xaxis_title="Month", yaxis_title="Balance (₹)")
    st.plotly_chart(fig, use_container_width=True)

SEED_PATH = os.path.join("data", "seed_scenarios.json")

def load_seed_scenarios():
    with open(SEED_PATH, "r", encoding="utf-8") as f:
        return json.load(f)

def pick_next_scenario(scores, history, seeds):
    """
    Simple routing:
    - If Risk is high (>= 70), prefer 'credit_apr' or 'scam'
    - If Wealth low (<= 35), prefer 'budgeting' or 'emergency_fund'
    - Else rotate to something not recently used
    """
    used = [h["concept"] for h in history][-3:] if history else []
    candidates = seeds[:]

    def prefer(concepts):
        return [s for s in seeds if s["concept"] in concepts and s["concept"] not in used] or \
               [s for s in seeds if s["concept"] in concepts]  # fallback

    if scores["risk"] >= 70:
        pool = prefer(["credit_apr", "scam"])
    elif scores["wealth"] <= 35:
        pool = prefer(["budgeting", "emergency_fund"])
    else:
        pool = [s for s in candidates if s["concept"] not in used] or candidates

    return random.choice(pool)


# ---------- UI ----------
st.title("💰 AI Financial Literacy Game (MVP)")
colA, colB = st.columns([1, 1])

with colA:
    if "session_id" not in st.session_state:
        if st.button("▶️ Start New Session"):
            start_session()
    else:
        st.info(f"Session: {st.session_state.session_id} | Turn: {st.session_state.turn_index}")

if "session_id" in st.session_state:
    sc = st.session_state.scenario
    st.subheader(sc["title"])
    st.write(sc["narrative"])

    choice = st.radio(
        "Choose an option:",
        [f"{c['id']}: {c['text']}" for c in sc["choices"]],
        index=0, key="choice_radio"
    )

    if st.button("Submit Choice"):
        picked_id = choice.split(":")[0].strip()
        sc = st.session_state.scenario

    # ----- RULE MATH (simple demo) -----
        months = 6
        timeline = []
        wealth_delta = risk_delta = literacy_delta = 0
        explanation = []

    # TODO: concept-specific logic goes here
    # if sc["concept"] == "credit_apr":
    #     ...
    # elif sc["concept"] == "emergency_fund":
    #     ...
    # elif sc["concept"] == "sip_investing":
    #     ...
    # elif sc["concept"] == "scam":
    #     ...
    # elif sc["concept"] == "budgeting":
    #     ...

    # Build and persist outcome (unchanged from your code)
        outcome = {
            "outcome_narrative": "Outcome calculated using transparent rules (demo).",
            "simulated_months": months,
            "wealth_delta": wealth_delta,
            "risk_delta": risk_delta,
            "literacy_delta": literacy_delta,
            "explanation_bullets": explanation,
            "next_hook": "Next scenario adapts to your scores."
        }

        sess = storage.get_session(st.session_state.session_id)
        new_wealth = max(0, min(100, sess["wealth"] + wealth_delta))
        new_risk   = max(0, min(100, sess["risk"]   + risk_delta))
        new_lit    = max(0, min(100, sess["literacy"] + literacy_delta))
        storage.update_session_scores(st.session_state.session_id, new_wealth, new_risk, new_lit)

        storage.insert_turn(
            session_id=st.session_state.session_id,
            turn_index=st.session_state.turn_index,
            scenario_json=json.dumps(sc),
            user_choice=picked_id,
            outcome_json=json.dumps(outcome),
            wealth_delta=wealth_delta, risk_delta=risk_delta, literacy_delta=literacy_delta
        )
        st.session_state.turn_index += 1

    # Show outcome + charts + sidebar (your existing UI code)

    # Keep simple history
        st.session_state.history.append({"title": sc["title"], "concept": sc["concept"]})
        if len(st.session_state.history) > 10:
            st.session_state.history = st.session_state.history[-10:]

    # Next scenario (rotate/adapt)
        st.session_state.scenario = pick_next_scenario(
            {"wealth": new_wealth, "risk": new_risk, "literacy": new_lit},
            st.session_state.history,
            st.session_state.seeds
        )


        # ----- RULE MATH (simple demo) -----
        months = 6
        timeline = []
        wealth_delta = risk_delta = literacy_delta = 0
        explanation = []
        if picked_id == "A":
            # revolve balance
            interest_paid, total_paid, remaining = simulate_credit_card_revolve(20000, 42.0, months=months)
            wealth_delta, risk_delta, literacy_delta = score_adjustments(
                interest_paid=interest_paid, started_sip=False, revolving=True, emergency_met=False
            )
            explanation = [
                "APR 42% ≈ 3.5% per month; compounding raises costs.",
                f"Interest paid in {months} months ≈ ₹{interest_paid}.",
                f"Remaining balance ≈ ₹{remaining}."
            ]
            # simple timeline: decreasing balance
            bal = 20000.0
            r = 0.42/12
            for m in range(months):
                bal = bal*(1+r) - max(bal*0.05, 200)
                timeline.append({"month": m+1, "balance": round(bal, 2)})
        elif picked_id == "B":
            # full auto-pay → no revolving interest
            wealth_delta, risk_delta, literacy_delta = score_adjustments(
                interest_paid=0.0, started_sip=False, revolving=False, emergency_met=False
            )
            explanation = [
                "Full payment avoids high-interest revolving debt.",
                "Cash flow tighter due to EMI, but no compounding interest.",
                "Maintain a budget to keep utilization low."
            ]
            # flat-ish timeline to show stable balance
            for m in range(months):
                timeline.append({"month": m+1, "balance": max(0, 20000 - (m+1)*(20000/6))})
        else:  # "C"
            # start SIP
            fv, gain = simulate_sip(2000, months)
            wealth_delta, risk_delta, literacy_delta = score_adjustments(
                interest_paid=0.0, started_sip=True, revolving=False, emergency_met=False
            )
            explanation = [
                f"SIP ₹2000/month for {months} months; demo FV ≈ ₹{fv}.",
                f"Estimated gain (demo) ≈ ₹{gain}. Returns vary.",
                "Invest after covering essentials and emergency fund."
            ]
            # timeline shows growing investment
            bal = 0.0
            for m in range(months):
                bal = bal*1.0064 + 2000
                timeline.append({"month": m+1, "balance": round(bal, 2)})

        outcome = {
            "outcome_narrative": "Outcome calculated using transparent rules (demo).",
            "simulated_months": months,
            "wealth_delta": wealth_delta,
            "risk_delta": risk_delta,
            "literacy_delta": literacy_delta,
            "explanation_bullets": explanation,
            "next_hook": "Emergency fund vs. EMI next."
        }

        # ----- PERSIST -----
        # Update & save
        sess = storage.get_session(st.session_state.session_id)
        new_wealth = max(0, min(100, sess["wealth"] + wealth_delta))
        new_risk   = max(0, min(100, sess["risk"]   + risk_delta))
        new_lit    = max(0, min(100, sess["literacy"] + literacy_delta))
        storage.update_session_scores(st.session_state.session_id, new_wealth, new_risk, new_lit)

        storage.insert_turn(
            session_id=st.session_state.session_id,
            turn_index=st.session_state.turn_index,
            scenario_json=json.dumps(sc),
            user_choice=picked_id,
            outcome_json=json.dumps(outcome),
            wealth_delta=wealth_delta, risk_delta=risk_delta, literacy_delta=literacy_delta
        )

        st.session_state.turn_index += 1

        # ----- UI: show outcome -----
        st.success(outcome["outcome_narrative"])
        st.write("**Explanation:**")
        for b in outcome["explanation_bullets"]:
            st.write(f"- {b}")

        st.subheader("📈 Balance Timeline (demo)")
        plot_timeline(timeline)

        # Scores panel
        st.sidebar.header("Scores")
        st.sidebar.metric("Wealth", new_wealth)
        st.sidebar.metric("Risk (lower better)", new_risk)
        st.sidebar.metric("Literacy", new_lit)

        # Next scenario hook (for now, regenerate same template)
        st.session_state.scenario = generate_scenario()

# Footer
st.caption("Educational simulation only. Not financial advice.")
