# Configuration guide

All settings come from environment variables (or a `.env` file in `backend/`). A real environment variable always wins
over `.env`. Copy `.env.example` to `.env` and edit it. Run `python manage.py check` after any change: it validates the
BCH settings (`dms.E…` = error, `dms.W…` = warning).

Setting variables in PowerShell for the current window: `$env:NAME = "value"`. In bash: `export NAME=value`.

## Django / security

| Variable | Default | Meaning |
|---|---|---|
| `DJANGO_SECRET_KEY` | none (**required**) | Long random string. Never commit it |
| `DJANGO_DEBUG` | `0` | `1` for local development only. With `0`, HTTPS redirect and secure cookies are enforced, so plain `http://` local runs need `1` |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | Comma-separated host names the API answers to |
| `CORS_ALLOWED_ORIGINS` | empty | Comma-separated frontend origins, e.g. `http://localhost:9000` |
| `SECURE_SSL_REDIRECT` | `1` (when not debug) | Disable only behind a proxy that already redirects |
| `JWT_ACCESS_MINUTES` / `JWT_REFRESH_DAYS` | `15` / `7` | Token lifetimes (refresh tokens rotate and are blacklisted) |
| `LOG_LEVEL` | `INFO` | Python log level |

## Database

| Variable | Default | Meaning |
|---|---|---|
| `POSTGRES_DB` / `POSTGRES_USER` / `POSTGRES_PASSWORD` | `dms` / `dms` / empty | PostgreSQL credentials |
| `POSTGRES_HOST` / `POSTGRES_PORT` | `localhost` / `5432` | Server location |
| `USE_SQLITE` | `0` | `1` uses a local `db.sqlite3` file (development and tests only) |

## Bitcoin Cash

| Variable | Default | Meaning |
|---|---|---|
| `BCH_NETWORK` | `chipnet` | `chipnet`, `testnet`, `regtest` or `mainnet`. Addresses of another network are rejected |
| `CASHSCRIPT_ARTIFACT_PATH` | `contracts/artifacts/DeadMansSwitch.json` | Compiled contract artifact provided by the contracts branch. Its hash is stored with every contract; changing the file for existing contracts is detected and refused |
| `CONTRACT_ADDRESS_TYPE` | `p2sh32` | `p2sh32` or `p2sh20`. Must match how the contracts team deploys |
| `ELECTRUM_HOST` / `ELECTRUM_PORT` | `chipnet.imaginary.cash` / `50002` | Electrum/Fulcrum chain server. **The default host is unverified**: confirm it is live (`GET /api/health/?chain=1`) |
| `ELECTRUM_USE_SSL` / `ELECTRUM_VERIFY_TLS` | `1` / `1` | Keep TLS verification on outside development |
| `ELECTRUM_TIMEOUT` | `15` | Seconds per chain request |
| `BCH_PROVIDER_CLASS` | Electrum provider | Dotted path of an alternative chain provider (tests use the in-memory fake) |

## Contract policy (baked into each contract when it is created)

| Variable | Default | Meaning |
|---|---|---|
| `MIN_INACTIVITY_SECONDS` | `512` | Shortest period owners may choose (512 s is the contract's granularity). Raise in production to forbid very short periods. The maximum is fixed at 65,535 × 512 s ≈ 388 days |
| `MINER_FEE_SATS` | `1000` | Fee reserved in every spending transaction. Changing it only affects contracts created afterwards |
| `MIN_CONFIRMATIONS` | `1` | Confirmations before a funding/check-in/claim counts. Raise to reduce re-org risk |

## Behaviour

| Variable | Default | Meaning |
|---|---|---|
| `APPROACHING_FRACTION` | `0.2` | "Approaching expiration" starts when this fraction of the period remains |
| `PENDING_TX_TTL_SECONDS` | `7200` | A transaction never seen on-chain for this long is marked `failed` |
| `CLAIM_CHALLENGE_TTL_SECONDS` | `600` | Lifetime of a beneficiary signed challenge |
| `REQUIRE_BENEFICIARY_SIGNATURE` | `0` | `1` makes the signed challenge mandatory for claims |
| `CELERY_BROKER_URL` | `redis://localhost:6379/0` | Only if you use Celery instead of cron + `manage.py run_monitor` |

## Production checklist

1. `DJANGO_DEBUG=0`, a strong `DJANGO_SECRET_KEY`, correct `DJANGO_ALLOWED_HOSTS` and `CORS_ALLOWED_ORIGINS`.
2. PostgreSQL (not SQLite); run `python manage.py migrate` and commit/keep the migrations.
3. Serve behind HTTPS (nginx or Caddy) with `gunicorn config.wsgi:application`.
4. **Run the monitor** (`python manage.py run_monitor` every minute, or Celery beat). Without it, deadline and confirmation
   events are only produced when someone calls the API. Watch `monitor_lag_seconds` on `GET /api/health/`.
5. Put the compiled artifact in place and make sure `python manage.py check` shows no warnings.
6. Keep `BCH_NETWORK=chipnet` until the whole system (including the contract) has been reviewed and tested.


## Security-related settings

| Variable | Default | Meaning |
|---|---|---|
| `NUM_PROXIES` | `0` | Reverse proxies in front of Django. `0` ignores `X-Forwarded-For` so clients cannot spoof their IP to dodge rate limits. Use `1` behind one nginx/Caddy; otherwise every client shares one limit. |
| `ADMIN_URL` | `admin/` | Path of the Django admin. Change it in production. |

Rate limits (in `config/settings.py`): `anon` 60/min, `user` 300/min, `auth` 10/min, `claim` 10/hour,
`claim_challenge` 30/hour, `chain` 120/min (endpoints that query the node). See `docs/SECURITY.md`.
