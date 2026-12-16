# Technical documentation

## 1. How enforcement works

The contract (`contracts/DeadMansSwitch.cash`) is a P2SH32 covenant holding a single UTXO.

- **Inactivity = UTXO age.** `claim`/`claimAll` require `tx.age >= period` (`OP_CHECKSEQUENCEVERIFY`).
  The claim transaction sets the input's `nSequence` to the encoded period (BIP68, time-based:
  `(1<<22) | ceil(seconds/512)`, version ≥ 2). Time is judged by the network via median-time-past, not by the backend.
- **Check-in** = owner-signed spend of the contract coin back to the same locking bytecode. A new output
  has age 0, so the clock restarts. It only counts once confirmed.
- **Claim** = no signature; outputs are fixed: `amount` → beneficiary, remainder → the contract itself
  (new coin → waiting period resets). If the balance is below `amount + fee + 546`, `claimAll` sweeps
  the balance to the beneficiary (final claim).
- **Recovery** = owner-signed, single output forced to `recoveryPkh`.
- Backend `last_activity_at` is a **cache** of the current UTXO's confirmation time, recomputed from the chain
  on every sync. It is never used to authorise a release.

## 2. Request flows

```
Owner check-in:  POST build/ ─► backend picks confirmed UTXO, builds tx, returns sighash
                 wallet signs ─► POST check-in/ {utxo, signature}
                 backend REBUILDS tx from chain data, attaches signature, mirrors covenant checks,
                 records Transaction (txid unique) + CheckInRecord, broadcasts → status pending
                 monitor/sync: confirmed → CheckInRecord.confirmed_at, event, UTXO age restarts
Claim:           POST claim/ (public) ─► pre-filter on time ─► build fixed-output tx ─► mirror checks ─►
                 record (unique live claim per UTXO) ─► broadcast. Node evaluates OP_CSV: the final authority
Funding:         owner pays address from wallet ─► POST funding/ {txid} ─► backend fetches tx from chain,
                 verifies output, records; contract becomes `funded` only when sync sees a confirmed UTXO
```

The client never supplies a transaction, only a signature, so malformed or tampered transactions cannot be
introduced. Duplicate submissions are idempotent (deterministic txid, unique constraint).

## 3. Security measures implemented

Argon2 password hashing; JWT with rotation + blacklist; owner-scoped querysets (404 for others' objects);
CashAddr checksum + network + P2PKH validation; txid format checks; signature-format checks and key-hash match;
unique txid / unique live claim per UTXO; `select_for_update` on state transitions; throttling; secrets from
environment; no key material stored (only the owner's public key); errors do not leak paths or internals.
**Optional claim challenge:** beneficiary signed-message verification (secp256k1 public-key recovery in pure Python;
checked against known curve vectors and round-trip tests; wallet compatibility unverified).
**Not implemented:** server-side verification of the owner's *transaction* signatures (the node verifies them when
the contract script runs; the backend checks structure and key hash only).

## 4. Limitations and unverified assumptions

1. **Nothing has run on Chipnet.** The contract has not been compiled; the placeholder test artifact is not the real script.
2. **Maximum period ≈ 388 days** (BIP68 field is 16 bits × 512 s); accepted by the project owner. Consequently the
   "years" unit only allows 1 year. The minimum is 512 s (configurable upward), and periods are rounded up to 512 s steps.
3. **Single managed UTXO.** Every function requires the contract input at index 0. Extra deposits to the
   address create additional coins that the contract cannot combine; the API reports `extra_utxo_count`.
   Fund each contract with one transaction, or top up only by re-spending (not implemented).
4. **MTP lag:** eligibility can trail wall-clock by roughly an hour. The API's `deadline_at` is advisory.
5. **Immutable parameters:** changing period/amount/beneficiary/recovery requires a new contract and migrating funds.
6. **Miner fee is a constructor constant** (`MINER_FEE_SATS`), so the contract cannot adapt to fee-rate changes.
7. **Reorgs:** a deep reorg could change confirmation state; sync re-derives state each pass but dedicated reorg
   handling is not implemented. `MIN_CONFIRMATIONS` can be raised.
8. **`cashscript.py` not used** (support for `tx.age`/introspection covenants unverified); redeem-script encoding
   and P2SH32 derivation are implemented in `blockchain/cashscript_service.py` from the CashScript conventions
   and are not yet cross-checked against the official SDK. **Do this first** (below).
9. The Electrum server host/port default is a guess to be verified.
10. The `claim` path with the `p2sh32` hash and **token-aware** flags, the `LockingBytecodeP2PKH` syntax and
    `cashc` version pragma follow CashScript 0.11 docs from memory and need compiler confirmation.

## 5. Chipnet verification checklist (the "Week 1 spike", still to do)

1. Compile: `bash scripts/compile_contract.sh`; fix any compiler errors in the `.cash` file.
2. Cross-check: `bash scripts/crosscheck_address.sh` derives the redeem script with both the Python code and the
   official CashScript SDK (sidecar) and must print `MATCH`; fix `_build_redeem_script` if not. If the SDK is needed for
   transaction building too, a runtime Node sidecar is pre-approved as the fallback.
3. Pick a live Chipnet Electrum/Fulcrum endpoint; set `ELECTRUM_*`.
4. Fund with a small amount from a Chipnet wallet; call `funding/`; confirm status `funded`.
5. Check-in: sign `sighash_hex` with the wallet key (Paytaca export or a test key) and broadcast; confirm the new UTXO.
   Confirm the sighash matches what the node expects (BIP143-style, redeem script as scriptCode).
6. Claim with the shortest allowed period (512 s): verify the node rejects early (`non-BIP68-final`) and accepts after.
7. Record results in a test log; only then update the README status table.

## 6. Module → file map

| Module | Files |
|---|---|
| 1 User management | `apps/accounts/*` |
| 2 Switch configuration | `apps/switches/*`, `apps/beneficiaries/models.py` |
| 3 Contract integration | `contracts/DeadMansSwitch.cash`, `blockchain/cashscript_service.py`, `apps/contracts/services.py` |
| 4 Check-in | `apps/checkins/*`, `apps/switches/views.py` (actions) |
| 5 Funding & balance | `apps/contracts/services.py` (`register_funding`, `sync_contract`, `get_balance`) |
| 6 Claims | `apps/claims/*` |
| 7 Recovery | `apps/recovery/*` |
| 8 Transaction monitoring | `apps/transactions/*`, `apps/contracts/tasks.py`, `run_monitor` |
| 9 Notifications | `apps/notifications/*` |
