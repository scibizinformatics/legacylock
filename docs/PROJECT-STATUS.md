# LegacyLock: project status

Last updated: Phase 1 complete, Phase 2 started (landing page).

## What is built and how it was checked

| Area | State | Checked by |
|---|---|---|
| Frontend (Vue 3, Quasar, Tailwind) | Landing page (hero, features, how it works, security, contract explainer, FAQ, footer), auth pages, dashboard and app pages | `vite build` passes. Pages show demo data when `VITE_USE_MOCK=true` |
| Backend (Express + SQLite) | Register, login, email verification, resend, forgot/reset password, assets, beneficiaries, check-ins, conditions, notifications, admin | Scripted end-to-end API test, all steps pass |
| Contracts (CashScript 0.14) | Starter `TimeLockVault` (claim after locktime, owner refund) | Compiles with `cashc`; SDK produces a chipnet contract address |
| Database schema | Full Prisma schema for PostgreSQL (all 12 required models plus `AuthToken`) | Parsed by Prisma's schema validator; a deliberately broken copy is rejected. **No migration has been run against a real PostgreSQL yet** |

## Not built yet

- PostgreSQL + Prisma wired into the backend (today the backend uses SQLite).
- Real contract: inactivity check-ins, multiple beneficiaries, output validation, security tests.
- WizardConnect / Paytaca connection and transaction signing.
- Blockchain verification of funding and claims (needs a BCH data provider).
- Client-side AES-256-GCM encryption and private file storage.
- Background release-monitoring worker.
- Frontend and backend automated tests, deployment configuration.

Nothing above should be described as working until it is built and tested.

## WizardConnect findings (from the official docs)

- Dapp packages: `@wizardconnect/core` (relay, key exchange) and `@wizardconnect/dapp` (`DappConnectionManager`). A React package exists; for Vue we use the dapp package directly.
- Flow: the dapp shows `relay.uri` as a QR code, the wallet scans it, the wallet sends xpubs in `wallet_ready`. The dapp derives public keys and addresses itself (paths `receive` = 0, `change` = 1, `defi` = 7).
- Signing: `signTransaction({ transaction: { transaction, sourceOutputs, userPrompt, broadcast }, inputPaths })` returns the signed transaction.
- Consequence for LegacyLock: the wallet does not hand over a single address. The app derives addresses from xpubs, looks up UTXOs through a BCH data provider, builds the funding or claim transaction, then asks the wallet to sign. We also verify the result on-chain independently, as required.
- The library is LGPL-3.0. Using it unmodified in this project is fine.

## Decisions needed before Phase 3 and 4

1. **PostgreSQL**: a free hosted database (Neon or Supabase) avoids installing it on Windows. Local Docker also works.
2. **BCH data provider**: options are an Electrum/Fulcrum server through the CashScript `ElectrumNetworkProvider`, or the Riften Labs indexer. Chipnet (test network) first.
3. **Encrypted file storage**: any private S3-compatible bucket (Cloudflare R2, Supabase Storage, AWS S3).
4. **Test wallet**: a Paytaca wallet set to chipnet with test coins (from a chipnet faucet) for end-to-end testing.

## Safety limits

- Mainnet must not be used until an independent smart-contract security review is done. That review cannot be replaced by our own tests.
- Real Paytaca signing can only be verified with a real wallet on chipnet. That test has to be run on your device.
