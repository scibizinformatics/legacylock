# LegacyLock

Blockchain-based conditional digital asset release system (Vue 3 + Quasar + Tailwind, Express, Bitcoin Cash / CashScript).

```
frontend/    Vue 3 + Quasar + Tailwind app
backend/     Express API (+ prisma/schema.prisma for the PostgreSQL migration)
contracts/   CashScript smart contracts, compiled with cashc
docs/        Architecture, status and decisions
```

## Run what exists today

Two terminals (see `backend/README.md` for email and `.env` setup):

```
cd backend  && npm install && npm run dev
cd frontend && npm install && npm run dev -- --host
```

Compile the starter contract: `cd contracts && npm install && npm run compile && npm run smoke`.

## Status

See `docs/PROJECT-STATUS.md` for what is built, what is verified, and the next phase.
