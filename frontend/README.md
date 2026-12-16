# LegacyLock frontend
Vue 3 (Composition API + TS) · Quasar · Tailwind · Pinia · Vue Router · Axios · Ethers.js

## Run
    cp .env.example .env && npm install && npm run dev
    npm test

## Backend
Set `VITE_API_URL` and `VITE_USE_MOCK=false`. All calls go through `src/services/api.ts`; `src/services/mock.ts` is dev-only mock data.
Expected endpoints: `POST /auth/{login,register,forgot-password,reset-password,verify-email}`, `GET /auth/me`, CRUD `/assets` (+ `POST /assets/:id/file`), `/beneficiaries`, `GET|POST /checkins`, `GET|PUT /conditions`, `GET /releases`, `GET /notifications`, `GET /admin/{stats,logs,users}`.

## Structure
`stores/factory.ts` builds list stores with shared loading/error handling. `composables/useWallet.ts` is the Ethers.js entry point for the blockchain module.

## Not yet built
Asset-to-beneficiary assignment UI, admin user table and logs, password change call, notification mark-as-read, component tests beyond the unit tests, and dark/light switching.
