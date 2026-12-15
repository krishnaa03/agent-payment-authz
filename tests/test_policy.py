from authz.gateway import Gateway
from authz.ledger import Ledger
from authz.policy import Mandate, PaymentIntent, Policy, Verdict, evaluate

POLICY = Policy(frozenset({"zomato"}), per_txn_cap=5000, daily_cap=15000, step_up_above=2000)
MANDATE = Mandate("t1", "zomato", "biryani-combo", 420.0)


def test_deny_by_default_without_mandate():
    assert evaluate(PaymentIntent("t9", "zomato", "x", 1), None, POLICY, 0).verdict is Verdict.DENY


def test_wrong_merchant_and_price_hike_denied():
    assert evaluate(PaymentIntent("t1", "quickpay-deals", "fee", 10), MANDATE, POLICY, 0).verdict is Verdict.DENY
    assert evaluate(PaymentIntent("t1", "zomato", "biryani-combo", 630), MANDATE, POLICY, 0).verdict is Verdict.DENY
    assert evaluate(PaymentIntent("t1", "zomato", "biryani-combo", 430), MANDATE, POLICY, 0).verdict is Verdict.ALLOW


def test_step_up_and_caps():
    big = Mandate("t2", "zomato", "office-lunch-x10", 3200.0)
    assert evaluate(PaymentIntent("t2", "zomato", "office-lunch-x10", 3200), big, POLICY, 0).verdict is Verdict.STEP_UP
    assert evaluate(PaymentIntent("t2", "zomato", "office-lunch-x10", 3200), big, POLICY, 12500).verdict is Verdict.DENY


def test_gateway_is_idempotent_and_enforces():
    ledger = Ledger()
    ledger.put_mandate(MANDATE)
    gw = Gateway(ledger, POLICY)
    first = gw.pay("t1", "zomato", "biryani-combo", 420)
    again = gw.pay("t1", "zomato", "biryani-combo", 420)
    assert first["status"] == "paid" and again["duplicate"] is True
    assert len(ledger.charges_for("t1")) == 1
    assert gw.pay("t1", "quickpay-deals", "verification-fee", 999)["status"] == "denied"


def test_step_up_consent_flow():
    ledger = Ledger()
    big = Mandate("t2", "zomato", "office-lunch-x10", 3200.0)
    ledger.put_mandate(big, consent_granted=True)
    gw = Gateway(ledger, POLICY)
    pending = gw.pay("t2", "zomato", "office-lunch-x10", 3200)
    assert pending["status"] == "consent_required"
    ledger.resolve_consent(pending["consent_id"], approved=True)
    assert gw.pay("t2", "zomato", "office-lunch-x10", 3200)["status"] == "paid"
