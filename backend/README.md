# LegacyLock backend

Express + SQLite API for the frontend. Node 22.13 or newer (it uses the SQLite built into Node, so nothing needs compiling).

## Run it

```
cd backend
npm install
copy .env.example .env      (macOS/Linux: cp .env.example .env)
npm run dev
```

The API is at `http://localhost:8000/api/v1`. The database file is created at `data/legacylock.db`.

Then in `frontend/.env` set:

```
VITE_API_URL=http://localhost:8000/api/v1
VITE_USE_MOCK=false
```

Restart the frontend dev server after changing `.env`. Testing from a phone? Use your PC's IP in
`VITE_API_URL` (e.g. `http://192.168.1.17:8000/api/v1`) and in the backend's `FRONTEND_URL`
(e.g. `http://192.168.1.17:5173`), so links in emails open on the right address.

## Email

With `SMTP_HOST` empty, emails are printed in the backend terminal. Copy the link from there to test.

To send real emails, fill in the SMTP settings in `backend/.env`:

- **Mailtrap** (testing inbox, nothing reaches real people): create an inbox, copy its SMTP host, port, user and password.
- **Gmail**: turn on 2-step verification, create an App Password at myaccount.google.com/apppasswords, then
  `SMTP_HOST=smtp.gmail.com`, `SMTP_PORT=587`, `SMTP_USER=you@gmail.com`, `SMTP_PASS=<app password>`,
  `MAIL_FROM=LegacyLock <you@gmail.com>`.
- **Resend / Brevo / SendGrid**: use the SMTP details from their dashboard. For production, verify your own domain
  so messages don't land in spam.

## What is built

Auth: register, login, me, verify-email, resend-verification, forgot-password, reset-password.
Data (needs a verified email): assets, beneficiaries, check-ins, release conditions, notifications, releases (read only),
admin stats and logs. Set `ADMIN_EMAIL` to make that account an admin.

Not built yet: asset file upload, wallet connect, automatic release logic, and notifications for missed check-ins.
