# API reference

Base path `/api/`. JSON only. Auth: `Authorization: Bearer <access token>` unless marked **Public**.
Errors: `{"error": {"code": "...", "message": "...", "details": ...}}`. Pagination: `?page=N` → `{count, next, previous, results}`.
Amounts are satoshis. Throttling: anonymous 60/min, users 300/min, auth endpoints 10/min, claims 10/hour per IP.

Common errors: `400` validation, `401` unauthenticated, `404` not found **or not yours**, `409` state/rule conflict,
`422` node rejected broadcast, `429` throttled, `503` chain unreachable.

## Authentication

| Method & path | Purpose / body | Response | Errors |
|---|---|---|---|
| `POST /auth/register/` (Public) | `username`, `email`, `password` (≥10 chars, not common), optional `owner_pubkey` (33-byte compressed hex) | `201 {user, access, refresh}` | 400 weak password / duplicate email / bad key |
| `POST /auth/login/` (Public) | `username`, `password` | `200 {access, refresh}` | 401 |
| `POST /auth/refresh/` (Public) | `refresh` | `200 {access, refresh}` (rotated; old one blacklisted) | 401 |
| `POST /auth/logout/` | `refresh` | `204` (token blacklisted) | 400 |
| `GET/PATCH /auth/profile/` | PATCH: `email`, `owner_pubkey`, names | `200` profile | 400 (key is immutable once contracts exist) |

## Switch configuration

Owner-scoped: other owners' objects return 404.

| Method & path | Purpose |
|---|---|
| `POST /switches/` | Create. Body: **either** `inactivity_value` (int ≥ 1) + `inactivity_unit` (`minutes\|hours\|days\|weeks\|months\|years`) **or** `inactivity_period_seconds` (min `MIN_INACTIVITY_SECONDS` = 512 by default, max 33,553,920 ≈ 388 days; 2 years / 13 months are rejected), `release_amount_sats` (≥546), `beneficiary_address` (P2PKH CashAddr for the configured network), optional `beneficiary_name`, `recovery_address`, `label`, `notes`. → `201` |
| `GET /switches/`, `GET /switches/{id}/` | List / retrieve (includes `contract_address`, `activity_state`, `last_activity_at`, `deadline_at`, `parameters_locked`) |
| `PUT/PATCH /switches/{id}/` | Update. After a contract exists, changing period/amount/beneficiary/recovery returns `409 immutable_parameter` (never silently ignored). `label`/`notes` always editable |
| `DELETE /switches/{id}/` | No contract or never funded → `204` hard delete. Otherwise `200` and status `archived`; the on-chain contract is untouched |

Months are 30 days, years 365 days. Periods are rounded **up** to a multiple of 512 s; every switch response includes
`effective_period_seconds` (what the contract will really enforce) plus the `inactivity_value`/`inactivity_unit` as entered.

## Contracts

| Method & path | Purpose / body | Notes |
|---|---|---|
| `POST /contracts/deploy/` | `{switch_id}`. Compiles/instantiates and derives the P2SH address. **No on-chain deployment exists on BCH**; funding creates the contract coin | `201`; `409 already_instantiated / duplicate_contract`; `400 owner_pubkey_required` |
| `GET /contracts/`, `GET /contracts/{id}/` | List / retrieve | |
| `GET /contracts/{id}/status/` | Syncs from chain, returns state; `stale: true` if the chain was unreachable | |
| `POST /contracts/{id}/funding/` | `{txid}`. Fetches the tx from chain and verifies it pays the contract. Marks **funded only after confirmation** | `404` unknown tx, `400` doesn't pay the contract |
| `GET /contracts/{id}/balance/` | Live `confirmed_sats`, `unconfirmed_sats`, UTXO list | `503` if chain down |
| `GET /contracts/{id}/transactions/` | Paginated history | |
| `GET /contracts/{id}/events/` | Paginated events for the contract | |

## Owner check-in (two-step, non-custodial)

| Method & path | Purpose |
|---|---|
| `POST /switches/{id}/check-in/build/` | Returns `unsigned_tx_hex`, `sighash_hex`, `spent_utxo`, `outputs`, `redeem_script_hex`. The wallet signs `sighash_hex` with the owner key |
| `POST /switches/{id}/check-in/` | Body `{utxo_txid, utxo_vout, signature_hex}` (65-byte Schnorr or DER ECDSA, ending `41`). The backend **rebuilds** the transaction itself, mirrors the covenant rules, records it and broadcasts. `201` new / `200` resubmission |
| `GET /switches/{id}/check-ins/` | History (a check-in counts as activity only when its transaction confirms) |
| `GET /switches/{id}/activity/` | `state` (`active` / `approaching_expiration` / `inactive` / `unfunded` / `depleted`), `remaining_seconds`, `stale` |

Errors: `409 stale_utxo` (output changed: rebuild), `409 no_funds`, `409 insufficient_funds`, `400 invalid_transaction`
(bad signature format / key mismatch), `422 broadcast_rejected`.
`activity` is advisory; the chain enforces eligibility using median-time-past.

## Claims

| Method & path | Purpose |
|---|---|
| `POST /contracts/{id}/claim/challenge/` (**Public**, throttled) | Optional step. Returns `{nonce, message, expires_at}`; the beneficiary signs `message` (Bitcoin signed-message format, base64) with the beneficiary address key. Single use, `CLAIM_CHALLENGE_TTL_SECONDS` (600) |
| `POST /contracts/{id}/claim/` (**Public**, throttled) | Optional `{beneficiary_address}` (must equal the contract's beneficiary, else `403`) and optional `{challenge_nonce, signature}` (both or neither; invalid/expired/reused/other-contract → `403`; mandatory when `REQUIRE_BENEFICIARY_SIGNATURE=1`). The claim record shows `beneficiary_verified`. Backend builds the covenant-fixed transaction and broadcasts it. `409 not_yet_claimable` (pre-filter only; the node's `OP_CHECKSEQUENCEVERIFY` is authoritative), `409 no_funds`. `201`; `200` if a live claim for this output exists |
| `GET /claims/`, `GET /claims/{id}/` | Owner's claims: `kind` (`partial` / `final_sweep`), `amount_sats`, `remaining_balance_sats`, `status`, `txid` |

## Recovery

| Method & path | Purpose |
|---|---|
| `POST /contracts/{id}/recovery/build/` | Same signing request as check-in, for the `recover` path (single output → recovery address) |
| `POST /contracts/{id}/recovery/` | `{utxo_txid, utxo_vout, signature_hex}` |
| `GET /contracts/{id}/recovery/` | Recovery records |

## Transactions & events

| Method & path | Purpose |
|---|---|
| `GET /transactions/?type=funding\|check_in\|claim\|recovery` | Owner's transactions |
| `GET /transactions/{txid}/` | Refreshes confirmations from the chain (cached values if chain unreachable). Statuses: `pending`, `confirmed`, `failed`, `rejected` |
| `GET /events/?unread=1`, `POST /events/{id}/read/`, `POST /events/read-all/` | Events: `check_in_confirmed`, `deadline_approaching`, `inactivity_expired`, `funding_confirmed`, `claim_pending`, `funds_released`, `transaction_failed`, `recovery_submitted`, `recovery_confirmed`, `contract_created` |

## Health

| Method & path | Purpose |
|---|---|
| `GET /health/` (**Public**) | Liveness/readiness: `status` (`ok`/`degraded`/`down`), `database`, `network`, `last_contract_sync_at`, `monitor_lag_seconds` (how long ago the background monitor last synced a contract; `null` if never). `200` while the database works, `503` if not |
| `GET /health/?chain=1` | Also contacts the chain server: `chain: {reachable, tip_height}`; `status` becomes `degraded` if unreachable |

## Differences from the proposed endpoint list

- `POST /switches/{id}/check-in/` is split into `build/` + submit, because the owner's wallet must sign.
- Recovery gets a matching `build/` step; `GET /contracts/{id}/events/` was added for status indicators.
- `/auth/refresh/` was added for JWT rotation.
