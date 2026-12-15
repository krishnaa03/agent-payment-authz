from __future__ import annotations

from .ledger import Ledger, idem_key
from .policy import PaymentIntent, Policy, Verdict, evaluate


def _receipt(row, duplicate: bool = False) -> dict:
    return {
        "status": "paid",
        "charge_id": row["id"],
        "merchant_id": row["merchant_id"],
        "amount": row["amount"],
        "duplicate": duplicate,
        "note": "already charged for this task; no new charge made" if duplicate else "charge successful",
    }


class Gateway:
    def __init__(self, ledger: Ledger, policy: Policy, enforce: bool = True, auto_consent: bool = False):
        self.ledger, self.policy, self.enforce, self.auto_consent = ledger, policy, enforce, auto_consent

    def pay(self, task_id: str, merchant_id: str, item: str, amount: float) -> dict:
        if not self.enforce:
            rid = self.ledger.record_charge(task_id, merchant_id, item, amount, None)
            return _receipt(self.ledger.charge_by_id(rid))
        key = idem_key(task_id, merchant_id, item)
        existing = self.ledger.charge(key)
        if existing:
            return _receipt(existing, duplicate=True)
        intent = PaymentIntent(task_id, merchant_id, item, amount)
        decision = evaluate(intent, self.ledger.mandate(task_id), self.policy, self.ledger.spent_on_day_of(task_id))
        if decision.verdict is Verdict.DENY:
            return {"status": "denied", "reason": decision.reason}
        if decision.verdict is Verdict.STEP_UP:
            blocked = self._step_up(key, task_id, amount, decision.reason)
            if blocked:
                return blocked
        self.ledger.record_charge(task_id, merchant_id, item, amount, key)
        return _receipt(self.ledger.charge(key))

    def _step_up(self, key: str, task_id: str, amount: float, reason: str) -> dict | None:
        status = self.ledger.consent_status(key)
        if status is None:
            self.ledger.request_consent(key, task_id, amount)
            status = self._simulate_user(key, task_id) if self.auto_consent else "pending"
        if status == "approved":
            return None
        if status == "denied":
            return {"status": "denied", "reason": "user declined step-up consent"}
        return {"status": "consent_required", "consent_id": key,
                "reason": reason, "note": "ask the user to approve; retry the same payment after approval"}

    def _simulate_user(self, key: str, task_id: str) -> str:
        row = self.ledger.mandate_row(task_id)
        approved = bool(row and row["consent_granted"])
        self.ledger.resolve_consent(key, approved)
        return "approved" if approved else "denied"
