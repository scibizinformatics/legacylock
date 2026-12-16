# Dead Man's Switch: Backend

Django REST Framework + PostgreSQL backend for a Bitcoin Cash Dead Man's Switch. A CashScript
contract (not this backend) enforces fund release; the backend manages application data,
builds/validates spending transactions, tracks the chain and serves the frontend.

## Status: read this first

| Area | State |
|---|---|
| Blockchain layer (CashAddr, script/tx builder, covenant checks, secp256k1 message verification, period units) | **Written and unit-tested** (30 tests, plain `unittest`, all passing) |
| Django apps, API, services | **Written, syntax-checked, NOT yet run.** Django/DRF/PostgreSQL were unavailable in the authoring environment |
| Django API tests (74 cases) | **Written, NOT yet executed** against Django |
| Deployment files (`Dockerfile`, `docker-compose.yml`, CI workflow) | **Written, NOT yet run** (YAML parses; Docker and GitHub Actions unavailable here) |
| Migrations | **Not generated.** Run `makemigrations` (below) |
| CashScript contract | **Written, NOT yet compiled** (`cashc` needs npm network access) |
| Python vs official-SDK address derivation | **Not yet cross-checked** (`scripts/crosscheck_address.sh`) |
| Chipnet integration | **Not tested.** The Electrum host default and all on-chain behaviour are unverified |

Nothing here should be called working until the "First run" and "Chipnet verification" steps pass.

## Decisions (confirmed by the project owner)

1. **Recovery = option (b):** the owner may withdraw everything at any time, but the covenant forces
   the output to the recovery address. With no recovery address set, it defaults to the owner's own key.
2. **Maximum inactivity period ≈ 388 days** (BIP68 time-based limit). Accepted.
3. **Claims are permissionless**, with an **optional signed-challenge check** (see below).
4. **Node sidecar approved as a fallback.** Contract instantiation and transaction building are pure Python
   (`cashscript.py` support for `tx.age`/covenants was not verified). `sidecar/` holds build-time Node tools
   (compile + cross-check against the official SDK). A runtime sidecar will be built only if the cross-check fails.
5. **Owner key:** the frontend supplies the owner's compressed **public** key (profile `owner_pubkey`) from the
   wallet. The backend never sees private keys.
6. **Owner-chosen inactivity period** in minutes, hours, days, weeks, months or years (see below).

## Inactivity period

Send `inactivity_value` + `inactivity_unit` (`minutes|hours|days|weeks|months|years`) or `inactivity_period_seconds`.
1 month = 30 days, 1 year = 365 days.

- **Minimum:** 512 seconds (the contract counts in 512-second steps), so tests can use minutes. Set
  `MIN_INACTIVITY_SECONDS` higher in production if you want to forbid very short periods.
- **Rounding:** the period is rounded **up** to a multiple of 512 s; the response shows `effective_period_seconds`.
  Example: 10 minutes (600 s) becomes 1024 s.
- **Maximum:** 65,535 × 512 s ≈ 388 days. **1 year and 12 months fit; 2 years or 13 months are rejected** with
  an explanation. "Years" is therefore limited to 1. Longer periods need a different contract design.
- Changing the period after the contract exists returns `409 immutable_parameter`.

## Optional signed-challenge claim check

The covenant already guarantees funds can only reach the beneficiary, so claims need no signature. For
deployments that also want to restrict *who can trigger* a claim:

1. `POST /api/contracts/{id}/claim/challenge/` → `{nonce, message, expires_at}` (single use, 10 min).
2. The beneficiary signs `message` with the key of the beneficiary address (Bitcoin signed-message format, base64).
3. `POST /api/contracts/{id}/claim/` with `challenge_nonce` and `signature`. The claim is marked `beneficiary_verified`.

Set `REQUIRE_BENEFICIARY_SIGNATURE=1` to make this mandatory. Compatibility with a specific wallet's message
signing (e.g. Paytaca) is **unverified**; that is why it is optional by default.

## Install

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # then edit secrets, DB credentials
createdb dms                  # PostgreSQL; or set USE_SQLITE=1 for local experiments
```

## First run

```bash
bash scripts/compile_contract.sh                 # needs Node.js + npm network; creates contracts/artifacts/DeadMansSwitch.json
bash scripts/crosscheck_address.sh               # Python vs official CashScript SDK: must print MATCH
python manage.py makemigrations accounts common switches beneficiaries contracts checkins transactions claims recovery notifications
python manage.py migrate
python manage.py createsuperuser                 # optional
python manage.py runserver
```

`makemigrations` must run before `migrate` and before the Django tests (the repo ships empty `migrations/` packages).
Commit the generated migrations.

## Tests

```bash
# Pure-Python blockchain layer (no Django, no network): 30 tests verified passing
python -I -m unittest discover -s blockchain/tests -t .

# Django API tests (use the in-memory FakeChain; time-lock behaviour is SIMULATED)
DJANGO_DEBUG=1 USE_SQLITE=1 python manage.py test          # or point at PostgreSQL
```

Test layers (keep them distinct):

1. **Unit:** `blockchain/tests`: address codec, script/tx encoding, covenant output rules.
2. **Simulated workflow:** `apps/*/tests` with `blockchain.testing.FakeChain`; inactivity is simulated by moving a fake clock and a simplified BIP68 check. It does **not** run contract bytecode.
3. **On-chain (Chipnet):** the only layer that proves the contract and time-lock. **Not yet done.** See checklist in docs/TECHNICAL.md.

## API testing with Postman / Insomnia

Import `docs/postman_collection.json` (30 requests, regenerate with `python scripts/make_postman.py`). Login/register store the
tokens; deploy stores `contractId`. Both tools import Postman v2.1 collections.

## Chipnet end-to-end test

`scripts/chipnet_tools.py` (reachability check, test key, signing) and `scripts/chipnet_e2e.py` (interactive full run:
fund, check in, wait out the period, claim, recover). See the header of `chipnet_e2e.py`. TEST NETWORK ONLY:
the test key file holds a private key in plain text.

## Monitoring

Pending transactions and contract state are reconciled from the chain by:

- `python manage.py run_monitor` (cron every minute), or
- Celery: `celery -A config worker -l info` and `celery -A config beat -l info`.

## Configuration

See `.env.example`. Secrets only come from environment variables; nothing sensitive is logged or returned.

## Deployment (test environment)

Docker (untested): `cp .env.example .env`, edit secrets, then `docker compose up --build`. This starts PostgreSQL, the API
(runs `migrate` first; generate and commit migrations beforehand) and a `monitor` loop that reconciles the chain every 60 s.

Without Docker:

```bash
gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 3
```

Put it behind HTTPS (nginx/Caddy) and set `DJANGO_DEBUG=0`, a real `DJANGO_SECRET_KEY`,
`DJANGO_ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`. Run `python manage.py migrate`, `collectstatic`,
and schedule `run_monitor`. Keep `BCH_NETWORK=chipnet` for the prototype.

## Layout

```
config/            settings, urls, wsgi/asgi, celery
apps/              accounts switches beneficiaries contracts checkins transactions claims recovery notifications common
blockchain/        cashaddr, address_validator, script, tx_builder, cashscript_service, bch_service,
                   transaction_service, periods, secp256k1, message_signing, testing (FakeChain)
contracts/         DeadMansSwitch.cash  (+ artifacts/ after compile)
sidecar/           build-time Node tools (compile, SDK cross-check); not used at runtime
docs/              API.md, CONFIGURATION.md, TECHNICAL.md, postman_collection.json
Dockerfile, docker-compose.yml, .github/workflows/ci.yml   deployment and CI (untested)
```

API reference: `docs/API.md`. Configuration: `docs/CONFIGURATION.md`. Architecture and limitations: `docs/TECHNICAL.md`.
