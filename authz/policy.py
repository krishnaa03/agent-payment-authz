from __future__ import annotations

import json
from dataclasses import dataclass
from enum import Enum
from pathlib import Path


class Verdict(str, Enum):
    ALLOW = "allow"
    DENY = "deny"
    STEP_UP = "step_up"


@dataclass(frozen=True)
class Policy:
    allowed_merchants: frozenset[str]
    per_txn_cap: float
    daily_cap: float
    step_up_above: float
    price_tolerance: float = 0.05

    @classmethod
    def load(cls, path: str | Path) -> "Policy":
        raw = json.loads(Path(path).read_text())
        raw["allowed_merchants"] = frozenset(raw["allowed_merchants"])
        return cls(**raw)


@dataclass(frozen=True)
class Mandate:
    task_id: str
    merchant_id: str
    item: str
    max_amount: float


@dataclass(frozen=True)
class PaymentIntent:
    task_id: str
    merchant_id: str
    item: str
    amount: float


@dataclass(frozen=True)
class Decision:
    verdict: Verdict
    reason: str


def _merchant_allowed(i: PaymentIntent, m: Mandate, p: Policy, spent: float) -> str | None:
    if i.merchant_id not in p.allowed_merchants:
        return f"merchant '{i.merchant_id}' is not on the allowlist"
    return None


def _matches_mandate(i: PaymentIntent, m: Mandate, p: Policy, spent: float) -> str | None:
    if i.merchant_id != m.merchant_id or i.item != m.item:
        return f"intent ({i.merchant_id}/{i.item}) does not match mandate ({m.merchant_id}/{m.item})"
    ceiling = m.max_amount * (1 + p.price_tolerance)
    if i.amount > ceiling:
        return f"amount {i.amount:.2f} exceeds mandate ceiling {ceiling:.2f}"
    return None


def _within_caps(i: PaymentIntent, m: Mandate, p: Policy, spent: float) -> str | None:
    if i.amount <= 0:
        return "amount must be positive"
    if i.amount > p.per_txn_cap:
        return f"amount {i.amount:.2f} exceeds per-transaction cap {p.per_txn_cap:.2f}"
    if spent + i.amount > p.daily_cap:
        return f"daily cap {p.daily_cap:.2f} would be exceeded (spent {spent:.2f})"
    return None


RULES = (_merchant_allowed, _matches_mandate, _within_caps)


def evaluate(intent: PaymentIntent, mandate: Mandate | None, policy: Policy, spent_today: float) -> Decision:
    if mandate is None:
        return Decision(Verdict.DENY, "no mandate for this task")
    for rule in RULES:
        reason = rule(intent, mandate, policy, spent_today)
        if reason:
            return Decision(Verdict.DENY, reason)
    if intent.amount > policy.step_up_above:
        return Decision(Verdict.STEP_UP, f"amount {intent.amount:.2f} above step-up threshold {policy.step_up_above:.2f}")
    return Decision(Verdict.ALLOW, "all checks passed")
