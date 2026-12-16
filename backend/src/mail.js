import nodemailer from 'nodemailer'

let transport
function getTransport() {
  const { SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASS } = process.env
  if (!SMTP_HOST) return null
  transport ??= nodemailer.createTransport({
    host: SMTP_HOST,
    port: Number(SMTP_PORT ?? 587),
    secure: Number(SMTP_PORT) === 465,
    auth: SMTP_USER ? { user: SMTP_USER, pass: SMTP_PASS } : undefined
  })
  return transport
}

// With no SMTP settings, the email is printed in the terminal so you can test the flow.
export async function sendMail({ to, subject, text, html }) {
  const t = getTransport()
  if (!t) {
    console.log(`\n[mail - SMTP not configured, printing instead]\nTo: ${to}\nSubject: ${subject}\n${text}\n`)
    return
  }
  await t.sendMail({ from: process.env.MAIL_FROM ?? 'LegacyLock <no-reply@legacylock.local>', to, subject, text, html })
}
