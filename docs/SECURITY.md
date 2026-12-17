# Security review

Scope: the Django/DRF API in this repository (permissions, input validation, rate limiting, settings,
error handling). The smart contract and the real network are outside this review.

Method: manual read-through of every view, serializer, service entry point and setting, followed by
regression tests for each finding. The Django tests have been run only on the developer's machine against the
simulated chain; none of this has been exercised against PostgreSQL or a live node.

## What was checked and found sound

| Area | Result |
|---|---|
| Object ownership | Switches, contracts, transactions, events and recovery are filtered by `owner=request.user`; another user's object is a 404, never a 403 that confirms it exists. Deploy re-checks switch ownership. |
| Anonymous endpoints | Only `claim`, `claim/challenge`, `health`, `/` , login and register are public; every other route needs a JWT (default permission is `IsAuthenticated`). |
| Private keys | Never received or stored. Only signatures and the owner's public key. |
| Transaction integrity | The client sends only a signature; the server rebuilds the transaction from chain data and checks the covenant rules before broadcasting. |
| Replay / double submit | Deterministic txids plus unique constraints; challenges are single-use and consumed atomically. |
| Passwords and tokens | Argon2 hashing, 10-character minimum, short-lived access tokens, rotating refresh tokens with a blacklist. |
| Logging | No signatures, raw transactions or secrets are logged. Internal blockchain configuration errors are masked in responses. |

## Findings and fixes

| # | Severity | Finding | Fix |
|---|---|---|---|
| 1 | **High** | `owner_pubkey` was only pattern-checked. A mistyped key that is not a point on secp256k1 has no private key, so a contract built from it could never be checked in to or recovered. The owner's funds would eventually go to the beneficiary. | `is_valid_pubkey()` checks the point is on the curve. Enforced at registration, on profile update, and again at deploy (`invalid_owner_pubkey`). |
| 2 | Medium | With `NUM_PROXIES` unset, DRF trusts the `X-Forwarded-For` header, so a client could send a random value on each request and bypass every rate limit (login, register, claim). | `NUM_PROXIES` is now set explicitly, default `0` (header ignored). Set it to `1` behind a single reverse proxy. |
| 3 | Medium | Endpoints that query the blockchain node on every call (`status`, `balance`, `funding`, `activity`, transaction detail) shared the general 300/min per-user limit, so one account could drive heavy load on the node. | New `chain` throttle scope, 120/min per user (`ChainThrottle`). |
| 4 | Low | `TESTING = "test" in sys.argv` was true for any command containing the word `test` (for example `createsuperuser --username test`), which would switch on the weak MD5 hasher and disable throttling and HTTPS redirect. | Only `manage.py test` counts. |
| 5 | Low | `POST /api/auth/logout/` with a JSON list as the body caused a server error, and a user could blacklist a refresh token belonging to someone else if they obtained it. | Non-object bodies return 400; the token must belong to the caller. |
| 6 | Low | The Django admin sat at the well-known `/admin/` path, and the Docker `web` port was published on every network interface. | `ADMIN_URL` setting; compose now binds the app to `127.0.0.1`. |

## Accepted risks and notes

- **Claim is permissionless by design.** Anyone who knows a contract's UUID can trigger a claim attempt and
  see the result. Funds can still only reach the beneficiary because the covenant fixes every output. UUIDs are
  unguessable. Anonymous calls are limited to 10 claims and 30 challenges per hour per IP.
  `REQUIRE_BENEFICIARY_SIGNATURE=1` restricts who may trigger one.
- **Registration reveals whether an email or username is taken** (needed for a usable sign-up form). It is
  limited to 10 requests per minute per IP.
- **Admin login is not rate limited** by DRF. Move it with `ADMIN_URL`, keep the admin behind the same TLS proxy,
  and consider a VPN or IP allow-list. Use a long superuser password.
- **Expired refresh tokens accumulate** in the blacklist tables. Schedule `python manage.py flushexpiredtokens`.
- **Not reviewed:** PostgreSQL behaviour under concurrent requests, the TLS reverse proxy configuration, the
  frontend, and the contract.
