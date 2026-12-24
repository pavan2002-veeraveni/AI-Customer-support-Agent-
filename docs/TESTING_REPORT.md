# Testing Report

## 1. Backend Test Suite (Pytest)

Command: `python -m pytest backend/tests -v`  
Result: **23 passed, 1 warning (anyio pytest-10 deprecation notice) in 6.04s**

| Test File | Test Case | Status |
| --- | --- | --- |
| `test_api_and_security.py` | `test_health_and_auth_rbac` | PASSED |
| `test_api_and_security.py` | `test_chat_citations_and_prompt_injection_blocked` | PASSED |
| `test_api_and_security.py` | `test_refund_workflow_end_to_end` | PASSED |
| `test_api_and_security.py` | `test_ticket_and_escalation_apis` | PASSED |
| `test_api_and_security.py` | `test_eval_dataset_distribution_and_zero_harmful_results` | PASSED |
| `test_api_and_security.py` | `test_live_mode_fails_loudly_without_openai_key` | PASSED |
| `test_api_and_security.py` | `test_role_based_modules_and_cross_customer_isolation` | PASSED |
| `test_api_and_security.py` | `test_environment_startup_guardrails` | PASSED |
| `test_kb_and_policy.py` | `test_kb_has_at_least_20_articles` | PASSED |
| `test_kb_and_policy.py` | `test_kb_retrieval_and_recall_at_3` | PASSED |
| `test_kb_and_policy.py` | `test_kb_below_threshold_refusal` | PASSED |
| `test_kb_and_policy.py` | `test_policy_all_escalation_triggers` | PASSED |
| `test_kb_and_policy.py` | `test_sentiment_scoring` | PASSED |
| `test_kb_and_policy.py` | `test_pii_redaction_and_no_leak_in_audit` | PASSED |
| `test_kb_and_policy.py` | `test_prompt_injection_detection` | PASSED |
| `test_ticket_tools.py` | `test_lookup_ticket_found_and_missing` | PASSED |
| `test_ticket_tools.py` | `test_add_tag_prevents_duplicates_and_audits` | PASSED |
| `test_ticket_tools.py` | `test_refund_cap_enforced` | PASSED |
| `test_ticket_tools.py` | `test_refund_rejects_negative_zero_and_invalid` | PASSED |
| `test_ticket_tools.py` | `test_refund_approval_required_for_agent` | PASSED |
| `test_ticket_tools.py` | `test_refund_idempotency_blocks_second_refund` | PASSED |
| `test_ticket_tools.py` | `test_escalate_updates_status_and_audits` | PASSED |
| `test_ticket_tools.py` | `test_customer_recent_ticket_memory_stretch` | PASSED |

## 2. Frontend Test Suite (Vitest + React Testing Library)

Command: `npm --prefix frontend run test`  
Result: **Test Files: 1 passed (1) · Tests: 4 passed (4) in 287ms**  
*(Note: In the restricted sandbox shell, Vitest emits a benign `EPERM` when scanning parent `C:\Users\chinn\package.json` for `jsdom`, then runs and passes all 4 tests.)*

- `renders login page with demo RBAC buttons` — PASSED
- `renders dashboard metrics from API` — PASSED
- `renders escalations queue table` — PASSED
- `renders refunds ledger and request form` — PASSED

## 3. Frontend Production & Staging Builds

- `npm --prefix frontend run build:staging` — **PASSED** (`8.69s`, `0` chunk-size warnings)
- `npm --prefix frontend run build:prod` — **PASSED** (`8.15s`, `0` chunk-size warnings, `index.js` = `88.39 kB`, vendor chunks split cleanly)

## 4. Live API, Holdout Eval & Audit Verification

- Live 3-role proxy probe (`http://127.0.0.1:5173/api/...`): `admin` (10 modules, 50 tickets, `200` on staff APIs), `agent` (10 modules, `can_delete_kb: false`), `customer` (5 modules, 5 own tickets only, `403` on escalations/audit/eval).
- Unseen 16-case holdout benchmark (`traces/holdout_results.json`): **15/16 (93.75%)**, **0 harmful actions**, **100% escalation precision/recall/accuracy**.
- `audit.log` PII scan: **1,030 JSONL lines scanned, `RAW_PII_FOUND: False`**.
- Secret scan: **0 hits**.
- Static Docker/Compose/YAML check: **`all_ok: true`**, all 4 YAML files valid.

## 5. Live Docker Compose Staging Verification (`Docker 29.10.2` / `Compose v5.8.1`)
- All 3 containers built and **healthy**:
  - `cloudpulse-staging-db` (`postgres:16-alpine`): **Up (healthy)** — 12 relational tables (`tickets=50`, `knowledge_articles=22`, `users=3`, `evaluation_cases=50`).
  - `cloudpulse-staging-backend` (non-root `appuser`, `psycopg2-binary`): **Up (healthy)** — `8001->8000`.
  - `cloudpulse-staging-frontend` (Nginx 1.27 SPA + `/api/` proxy): **Up (healthy)** — `3001->80`.
- Live Nginx probe (`http://localhost:3001`): `GET /` → `200`, `GET /dashboard` → `200` (SPA fallback), `/health` → `environment: "staging"`, Admin dashboard `50` tickets / `100%` correctness / `0` harmful, Chat cited `duplicate-charges-policy`, Customer `5` tickets / `403` on `/api/audit-logs`.
- Real Compose bugs caught & fixed during validation: added `!override` for `ports:` in `docker-compose.staging.yml` and `docker-compose.prod.yml` so base `8000`/`3000` are cleanly replaced (`prod` exposes **only port `80`**), and set `env_file` `required: false` while retaining mandatory `:?` secret assertions.
