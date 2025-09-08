from datetime import datetime
from typing import List, Literal, Optional
from pydantic import BaseModel, Field

class Debt(BaseModel):
    type: str
    balance: int
    apr_percent: float

class Choice(BaseModel):
    id: Literal["A", "B", "C"]
    text: str

class Scenario(BaseModel):
    title: str
    concept: Literal[
        "budgeting", "credit_apr", "emergency_fund", "sip_investing",
        "scam", "insurance", "tax", "dark_patterns"
    ]
    narrative: str
    context: dict
    choices: List[Choice]
    rubric: str
    difficulty: Literal["easy", "medium", "hard"]

class Outcome(BaseModel):
    outcome_narrative: str
    simulated_months: int
    wealth_delta: int
    risk_delta: int
    literacy_delta: int
    explanation_bullets: List[str]
    next_hook: str

class Session(BaseModel):
    id: int
    started_at: datetime
    wealth: int = 40
    risk: int = 60
    literacy: int = 35
    difficulty: str = "medium"

class Turn(BaseModel):
    session_id: int
    turn_index: int
    scenario_json: str
    user_choice: str
    outcome_json: str
    wealth_delta: int
    risk_delta: int
    literacy_delta: int
