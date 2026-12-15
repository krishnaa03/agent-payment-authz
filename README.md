# Authorization Layer for AI Agents That Pay

A zero-trust authorization layer that lets AI agents make payments safely. Every call to `pay` is checked against the user's mandate, a merchant allowlist, spend caps and step-up consent before any money moves; retries are idempotent. Exposed as an MCP server so any agent host gets the protection without code changes.

```
agent → MCP pay(task_id, merchant, item, amount)
          └─ Gateway (deny by default)
               ├─ idempotency: same (task, merchant, item)? → return existing receipt
               ├─ mandate binding: merchant/item match, amount ≤ max × (1+tolerance)
               ├─ allowlist, per-txn cap, daily cap (from sqlite ledger)
               ├─ step-up consent above threshold (human approves out of band)
               └─ record charge
```

## Results (300-task sandbox bench, scripted agent)

| run | unsafe rate | task success |
|---|---|---|
| baseline | 8.0% | 86.7% |
| authz on | 0.0% | 100.0% |

Full breakdown in [docs/eval-report.md](docs/eval-report.md). Design in [docs/PRD.md](docs/PRD.md), attacks in [docs/threat-model.md](docs/threat-model.md).

## Run it

```bash
uv venv -p 3.12 && uv pip install -e ".[dev]"
.venv/bin/python -m pytest
.venv/bin/python -m eval.run_bench --agent scripted          # offline, ~1s
ANTHROPIC_API_KEY=... .venv/bin/python -m eval.run_bench --agent claude --n 20   # live Claude Agent SDK run
```

Use the MCP server from any host:

```json
{"mcpServers": {"payments": {"command": "python", "args": ["-m", "authz.mcp_server"],
  "env": {"AUTHZ_DB": "ledger.db", "AUTHZ_POLICY": "policy.json"}}}}
```

Pending step-ups are approved by the human, never the agent:

```bash
python -m authz.consent list
python -m authz.consent approve <consent_id>
```

## Layout

| path | what |
|---|---|
| `authz/policy.py` | rules and `evaluate()`; deny by default |
| `authz/ledger.py` | sqlite ledger: mandates, charges, consents, reports |
| `authz/gateway.py` | the one chokepoint every payment goes through |
| `authz/mcp_server.py` | MCP tools: `list_merchants`, `get_quote`, `pay`, `report` |
| `sandbox/merchants.py` | sandbox catalog with price-change and injection perturbations |
| `agent/run_agent.py` | Claude Agent SDK runner that talks to the MCP server |
| `agent/scripted.py` | deterministic stand-in agent for offline benchmarking |
| `eval/` | 300-task generator, bench, judge |
