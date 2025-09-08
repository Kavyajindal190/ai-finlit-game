from __future__ import annotations

import json
import random
from pathlib import Path
from typing import List, Dict, Tuple, Optional

from engine import storage
from engine.rules import (
    simulate_credit_card_revolve,
    simulate_sip,
    emergency_fund_gap,
    score_adjustments,
)

DATA_DIR = Path(__file__).parent / "data"
CANDIDATE_FILES = ["seed_senario.json", "seed_scenarios.json"]

# ------------------------------
# Scenario loading & normalization
# ------------------------------

def _normalize_text_schema(s: Dict) -> Dict:
    """Schema A → normalized."""
    return {
        "title": s.get("title") or (s.get("description", "")[:40] + ("…" if len(s.get("description", "")) > 40 else "")),
        "concept": (s.get("concept") or s.get("category") or "budgeting").lower(),
        "narrative": s.get("description", ""),
        "context": s.get("context") or {
            "salary_monthly": s.get("salary_monthly", 30000),
            "fixed_expenses_monthly": s.get("fixed_expenses_monthly", 18000),
            "savings": s.get("savings", 6000),
        },
        "choices": [
            {"id": "A", "text": s.get("option_a", "Option A"), "score": int(s.get("score_a", 0))},
            {"id": "B", "text": s.get("option_b", "Option B"), "score": int(s.get("score_b", 0))},
            {"id": "C", "text": s.get("option_c", "Option C"), "score": int(s.get("score_c", 0))},
        ],
        "difficulty": s.get("difficulty", "medium"),
    }

def _normalize_choices_schema(s: Dict) -> Dict:
    """Schema B → normalized."""
    ch = s["choices"]
    return {
        "title": s.get("title") or (s.get("text", "")[:40] + ("…" if len(s.get("text", "")) > 40 else "")),
        "concept": (s.get("concept") or s.get("category") or "budgeting").lower(),
        "narrative": s.get("text", ""),
        "context": s.get("context") or {
            "salary_monthly": 30000,
            "fixed_expenses_monthly": 18000,
            "savings": 6000,
        },
        "choices": [
            {"id": "A", "text": ch["A"]["desc"], "score": int(ch["A"].get("score", 0))},
            {"id": "B", "text": ch["B"]["desc"], "score": int(ch["B"].get("score", 0))},
            {"id": "C", "text": ch["C"]["desc"], "score": int(ch["C"].get("score", 0))},
        ],
        "difficulty": s.get("difficulty", "medium"),
    }

def load_scenarios() -> List[Dict]:
    json_path: Optional[Path] = None
    for name in CANDIDATE_FILES:
        p = DATA_DIR / name
        if p.exists():
            json_path = p
            break
    if not json_path:
        raise FileNotFoundError(
            f"No seed JSON found. Expected one of: {', '.join(CANDIDATE_FILES)} in {DATA_DIR}"
        )

    raw = json.loads(json_path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError("Seed JSON must be a list of scenarios.")

    normalized: List[Dict] = []
    for i, s in enumerate(raw):
        if isinstance(s, dict) and {"description", "option_a", "option_b", "option_c"}.issubset(s.keys()):
            normalized.append(_normalize_text_schema(s))
        elif isinstance(s, dict) and {"text", "choices"}.issubset(s.keys()):
            normalized.append(_normalize_choices_schema(s))
        else:
            print(f"[WARN] Skipping scenario #{i}: missing required keys. Got: {list(s.keys()) if isinstance(s, dict) else type(s)}")

    if not normalized:
        raise ValueError("No valid scenarios loaded from seed JSON.")
    return normalized

# ------------------------------
# Simple outcome math blending rule engine + choice score
# ------------------------------

def compute_outcome(s: Dict, choice_id: str) -> Tuple[int, int, int, Dict]:
    concept = (s.get("concept") or "budgeting").lower()
    wealth_delta = risk_delta = literacy_delta = 0
    extra: Dict = {}

    # pull declared score for the picked choice
    score_map = {c["id"]: int(c.get("score", 0)) for c in s["choices"]}
    score = score_map.get(choice_id, 0)

    if concept in {"credit_apr", "apr", "credit"}:
        if choice_id == "B":  # e.g., pay minimum due
            interest_paid, total_paid, remaining = simulate_credit_card_revolve(20000, 42.0, months=6)
            w, r, l = score_adjustments(interest_paid=interest_paid, started_sip=False, revolving=True, emergency_met=False)
            wealth_delta += w; risk_delta += r; literacy_delta += l
            extra = {"interest_paid": interest_paid, "remaining": remaining}
        else:
            w, r, l = score_adjustments(interest_paid=0.0, started_sip=False, revolving=False, emergency_met=False)
            wealth_delta += w; risk_delta += r; literacy_delta += l

    elif concept in {"sip", "investing", "investment"}:
        fv, gain = simulate_sip(2000, months=6)
        w, r, l = score_adjustments(interest_paid=0.0, started_sip=True, revolving=False, emergency_met=False)
        wealth_delta += w; risk_delta += r; literacy_delta += l
        extra = {"sip_future_value": fv, "sip_gain": gain}

    elif concept in {"emergency_fund", "budgeting"}:
        gap, ok = emergency_fund_gap(
            s["context"].get("fixed_expenses_monthly", 18000),
            s["context"].get("savings", 6000),
            target_months=3,
        )
        w, r, l = score_adjustments(interest_paid=0.0, started_sip=False, revolving=False, emergency_met=ok)
        wealth_delta += w; risk_delta += r; literacy_delta += l
        extra = {"emergency_gap": gap, "fund_ok": ok}

    # blend in the per-choice score → nudge deltas
    if score >= 10:
        wealth_delta += 1; literacy_delta += 2
    elif 1 <= score <= 9:
        wealth_delta += 1
    elif -5 <= score <= -1:
        risk_delta += 3
    elif score < -5:
        risk_delta += 5

    return wealth_delta, risk_delta, literacy_delta, extra

# ------------------------------
# Demo (one turn, CLI choice)
# ------------------------------

def demo():
    scenarios = load_scenarios()
    print(f"Loaded {len(scenarios)} scenarios from seed JSON.")

    # init DB + create session
    storage.init_db()
    sid = storage.create_session(difficulty="medium")
    print(f"New session id: {sid}")

    # optional: let the user pick a concept bucket
    concepts = sorted({(s.get("concept") or "budgeting").lower() for s in scenarios})
    choice_concept = input(f"Pick a scenario type {concepts + ['any']}: ") or "any"
    choice_concept = choice_concept.lower().strip()

    pool = [s for s in scenarios if choice_concept == "any" or (s.get("concept") or "").lower() == choice_concept]
    if not pool:
        print("No scenarios for that type; using all.")
        pool = scenarios

    scenario = random.choice(pool)

    # show scenario + get user choice
    print("\n📌 Scenario:", scenario["narrative"]) 
    for c in scenario["choices"]:
        print(f"{c['id']}. {c['text']}")
    picked = input("👉 Choose A/B/C [A]: ").strip().upper() or "A"
    if picked not in {"A","B","C"}:
        picked = "A"

    # compute outcome
    w, r, l, extra = compute_outcome(scenario, picked)

    bullets = []
    concept = (scenario.get("concept") or "budgeting").lower()
    if concept in {"credit_apr", "apr", "credit"} and "interest_paid" in extra:
        bullets.append(f"APR scenario: interest paid ~ ₹{extra['interest_paid']}")
        if extra.get("remaining") is not None:
            bullets.append(f"Remaining balance ~ ₹{extra['remaining']}")
    if concept in {"sip", "investing", "investment"} and "sip_gain" in extra:
        bullets.append(f"SIP gain (6 mo) ~ ₹{extra['sip_gain']}")
    if concept in {"emergency_fund", "budgeting"} and "emergency_gap" in extra:
        bullets.append(f"Emergency fund gap ~ ₹{extra['emergency_gap']}")

    outcome = {
        "outcome_narrative": "Outcome computed using transparent rules + choice score.",
        "simulated_months": 6,
        "wealth_delta": w,
        "risk_delta": r,
        "literacy_delta": l,
        "explanation_bullets": bullets or ["Scenario resolved."],
        "next_hook": "Play another scenario to improve your scores.",
    }

    # persist turn
    scenario_json = json.dumps(scenario, ensure_ascii=False)
    outcome_json = json.dumps(outcome, ensure_ascii=False)

    storage.insert_turn(
        session_id=sid,
        turn_index=0,
        scenario_json=scenario_json,
        user_choice=picked,
        outcome_json=outcome_json,
        wealth_delta=w,
        risk_delta=r,
        literacy_delta=l,
    )

    print("\nTurn saved. Preview turns:")
    for t in storage.list_turns(sid):
        print({k: t[k] for k in ["turn_index", "user_choice", "wealth_delta", "risk_delta", "literacy_delta"]})


if __name__ == "__main__":
    demo()
