# engine/rules.py
from dataclasses import dataclass
from typing import List, Tuple

@dataclass
class MonthPoint:
    month: int
    balance: float

@dataclass
class MathResult:
    wealth_delta: int
    risk_delta: int
    literacy_delta: int
    timeline: List[MonthPoint]

def apr_monthly(apr_percent: float) -> float:
    return apr_percent / 12.0 / 100.0

def simulate_credit_card_revolve(
    initial_balance: float,
    apr_percent: float,
    months: int = 6,
    min_due_rate: float = 0.05,
    min_due_floor: float = 200.0
) -> Tuple[float, float, float]:
    """Simulate paying only minimum due on a credit-card balance.
    Returns (interest_paid, total_paid, remaining_balance)."""
    r = apr_monthly(apr_percent)
    balance = float(initial_balance)
    interest_paid = 0.0
    total_paid = 0.0
    for _ in range(months):
        interest = balance * r
        interest_paid += interest
        balance += interest
        min_due = max(balance * min_due_rate, min_due_floor)
        payment = min(min_due, balance)
        balance -= payment
        total_paid += payment
    return round(interest_paid, 2), round(total_paid, 2), round(balance, 2)

def simulate_sip(monthly_invest: float, months: int, monthly_return_rate: float = 0.0064) -> Tuple[float, float]:
    """Future value of a SIP with end-of-month deposits. Returns (FV, gain)."""
    fv = 0.0
    for _ in range(months):
        fv = fv * (1 + monthly_return_rate) + monthly_invest
    total = monthly_invest * months
    return round(fv, 2), round(fv - total, 2)

def emergency_fund_gap(expenses_monthly: float, savings: float, target_months: int = 3) -> Tuple[float, bool]:
    target = expenses_monthly * target_months
    gap = max(0.0, target - savings)
    return round(gap, 2), gap == 0.0

def score_adjustments(
    interest_paid: float = 0.0,
    started_sip: bool = False,
    revolving: bool = False,
    emergency_met: bool = False
) -> Tuple[int, int, int]:
    """Return (wealth_delta, risk_delta, literacy_delta)."""
    wealth = 0
    risk = 0
    literacy = 0
    wealth -= int(interest_paid // 1000)  # penalize heavy interest
    if started_sip:
        wealth += 1
    if revolving:
        risk += 10
    if emergency_met:
        risk -= 5
    if started_sip or emergency_met:
        literacy += 2
    return wealth, risk, literacy
