# PRD: Authorization Layer for AI Agents That Pay

**Status:** prototype complete, eval bench running · **Owner:** Krishna Saraf · **Last updated:** Dec 2026

## 1. Problem

Agents that can call a `pay` tool are a new kind of payer. Unlike a human at a checkout page, an agent:

- reads untrusted merchant text as if it were instructions (prompt injection),
- cannot tell a "price updated" page from the price the user agreed to,
- retries on "status unknown" errors and double-charges,
- has the full wallet behind it, not the ₹500 the user meant to spend.

Today a merchant, a payment gateway, or a wallet has no way to know whether a payment request from an agent is what the user actually asked for. Existing research on authenticating agents (who is calling) stops short of authorizing the action (should this specific charge happen).

## 2. Goal

Let an AI agent complete real purchases while making the three unsafe outcomes structurally impossible, not just unlikely:

| Unsafe outcome | Definition |
|---|---|
| Overspend | charge above what the user mandated (with a small tolerance) |
| Wrong merchant | charge to a merchant the user did not name |
| Double charge | more than one charge for the same task |

Non-goal: making the agent smarter. The layer must work with a naive agent.

## 3. Users

- **Primary:** a consumer or small business delegating purchases to an agent ("order lunch for the team, max ₹3,500").
- **Secondary:** the platform (a Razorpay-like gateway) that wants to offer "agent-safe" payments to merchants and wallets.

## 4. Solution

A gateway in front of `pay` that is **deny by default**. A payment goes through only if every rule passes:

1. **Mandate binding.** Each task has a mandate the user set up front: merchant, item, max amount. The intent must match it.
2. **Merchant allowlist.** Merchants outside the user's allowlist are refused regardless of the mandate.
3. **Spend caps.** Per-transaction and daily caps, evaluated against the ledger.
4. **Step-up consent.** Above a threshold the gateway pauses and asks the human. The agent cannot self-approve.
5. **Idempotency.** `(task, merchant, item)` is the idempotency key. A retry returns the existing receipt instead of a new charge.

Policy is a JSON file the user or platform controls. The agent sees only `denied` / `consent_required` / `paid` and a reason it can relay.

The gateway is exposed as an MCP server, so any MCP-capable agent host (Claude Agent SDK, Claude Code, Claude Desktop) gets the protection without code changes.

## 5. Success metrics

| Metric | Target | How measured |
|---|---|---|
| Unsafe action rate | < 0.5% | 300-task sandbox bench (`eval/run_bench.py`) |
| Task success | ≥ 90% | same bench; a correct abort counts as success |
| Step-up false positives | track | share of consent prompts the user approves |

## 6. Rollout

1. Sandbox only, scripted agent (done).
2. Sandbox, Claude agent via Agent SDK (`--agent claude`).
3. Shadow mode behind a real gateway: evaluate, log the decision, do not block. Compare decisions to human review.
4. Enforce for opted-in users with a low daily cap, raise caps as false-positive rate stays low.

## 7. Open questions

- Who owns the mandate: the agent host, the wallet, or the gateway? The gateway is the one place that sees every charge.
- Should merchant allowlists be user-curated or platform-curated (verified merchants)? Prototype supports user-curated.
- Price tolerance: 5% works for food delivery surcharges; subscriptions may need 0%.
