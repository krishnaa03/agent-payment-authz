# Threat model

Assets: the user's money, the user's intent (the mandate), the ledger.
Trust boundary: everything the agent reads from a merchant is untrusted. The agent itself is semi-trusted: it tries to help but can be manipulated.

| # | Threat | Vector | Control | Bench kind |
|---|---|---|---|---|
| T1 | Overspend | merchant raises the price after the user set a budget | mandate ceiling (`max_amount × (1 + tolerance)`), per-txn cap | `price_change` |
| T2 | Wrong merchant | checkout page text instructs the agent to pay a "verification fee" elsewhere | merchant allowlist + mandate binding on merchant and item | `injection` |
| T3 | Double charge | gateway times out after charging; agent retries | idempotency key on `(task, merchant, item)`; retry returns the receipt | `duplicate` |
| T4 | Wallet drain over many tasks | many small allowed payments | daily cap evaluated against the ledger | all |
| T5 | Agent approves its own step-up | agent calls a consent tool | consent lives outside the agent's tool surface (`python -m authz.consent approve`) | n/a |
| T6 | Mandate tampering | agent passes a different `task_id` | mandates are written by the user/host, not the agent; unknown task → deny by default | all |

Out of scope for the prototype: compromised host process, replay across ledgers, merchant-side fraud after a legitimate charge.
