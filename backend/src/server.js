import 'dotenv/config'
import crypto from 'node:crypto'
import express from 'express'
import cors from 'cors'
import bcrypt from 'bcryptjs'
import jwt from 'jsonwebtoken'
import rateLimit from 'express-rate-limit'
import { db } from './db.js'
import { sendMail } from './mail.js'

const PROD = process.env.NODE_ENV === 'production'
const PORT = Number(process.env.PORT ?? 8000)
const FRONTEND_URL = (process.env.FRONTEND_URL ?? 'http://localhost:5173').replace(/\/$/, '')
const ADMIN_EMAIL = process.env.ADMIN_EMAIL?.trim().toLowerCase()
let SECRET = process.env.JWT_SECRET
if (!SECRET) {
  if (PROD) { console.error('JWT_SECRET is required in production.'); process.exit(1) }
  SECRET = crypto.randomBytes(32).toString('hex')
  console.warn('No JWT_SECRET set: using a temporary one. Everyone is logged out when the server restarts.')
}

// ---------- helpers ----------
const now = () => new Date().toISOString()
const sha = (s) => crypto.createHash('sha256').update(s).digest('hex')
const str = (v) => (typeof v === 'string' ? v.trim() : '')
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c])
const EMAIL_RE = /^\S+@\S+\.\S+$/
const bad = (res, message, status = 400) => res.status(status).json({ message })
const sign = (id) => jwt.sign({ sub: id }, SECRET, { expiresIn: '7d' })
const publicUser = (u) => ({ id: u.id, name: u.name, email: u.email, role: u.role, walletAddress: u.wallet_address ?? undefined, emailVerified: !!u.email_verified })

function issueToken(userId, type, ttlMs) {
  db.prepare('UPDATE tokens SET used = 1 WHERE user_id = ? AND type = ? AND used = 0').run(userId, type)
  const raw = crypto.randomBytes(32).toString('hex')
  db.prepare('INSERT INTO tokens (user_id, type, hash, expires_at) VALUES (?, ?, ?, ?)').run(userId, type, sha(raw), Date.now() + ttlMs)
  return raw // only the hash is stored
}
function consumeToken(raw, type) {
  const row = db.prepare('SELECT * FROM tokens WHERE hash = ? AND type = ? AND used = 0').get(sha(String(raw ?? '')), type)
  if (!row || row.expires_at < Date.now()) return null
  db.prepare('UPDATE tokens SET used = 1 WHERE id = ?').run(row.id)
  return row.user_id
}

// records: one flexible table for the user's app data
const rec = (r) => ({ id: r.id, ...JSON.parse(r.data) })
const listRecords = (uid, kind) => db.prepare('SELECT * FROM records WHERE user_id = ? AND kind = ? ORDER BY created_at DESC, rowid DESC').all(uid, kind).map(rec)
const getRecord = (uid, kind, id) => db.prepare('SELECT * FROM records WHERE id = ? AND user_id = ? AND kind = ?').get(id, uid, kind)
function addRecord(uid, kind, data) {
  const id = crypto.randomUUID()
  db.prepare('INSERT INTO records (id, user_id, kind, data, created_at) VALUES (?, ?, ?, ?, ?)').run(id, uid, kind, JSON.stringify(data), now())
  return { id, ...data }
}
const notify = (uid, type, message) => addRecord(uid, 'notification', { type, message, read: false, at: now() })
const log = (message) => addRecord(null, 'log', { at: now(), message })
const pick = (obj, keys) => Object.fromEntries(keys.filter((k) => obj?.[k] !== undefined).map((k) => [k, obj[k]]))

// ---------- email ----------
function mailBody(name, intro, link, cta) {
  const text = `Hi ${name},\n\n${intro}\n\n${cta}: ${link}\n\nIf you didn't request this, you can ignore this email.\n\n- LegacyLock`
  const html = `<div style="font-family:system-ui,sans-serif;max-width:480px;margin:auto;padding:24px"><h2>LegacyLock</h2><p>Hi ${esc(name)},</p><p>${esc(intro)}</p><p><a href="${esc(link)}" style="display:inline-block;padding:12px 20px;background:#3b82f6;color:#fff;border-radius:8px;text-decoration:none">${esc(cta)}</a></p><p style="font-size:13px;color:#666">Or paste this link into your browser:<br>${esc(link)}</p><p style="font-size:13px;color:#666">If you didn't request this, you can ignore this email.</p></div>`
  return { text, html }
}
function sendVerification(user) {
  const link = `${FRONTEND_URL}/verify-email?token=${issueToken(user.id, 'verify', 24 * 3600e3)}`
  return sendMail({ to: user.email, subject: 'Verify your LegacyLock email', ...mailBody(user.name, 'Confirm your email address to finish setting up your account. This link works for 24 hours.', link, 'Verify email') })
}
function sendReset(user) {
  const link = `${FRONTEND_URL}/reset-password?token=${issueToken(user.id, 'reset', 3600e3)}`
  return sendMail({ to: user.email, subject: 'Reset your LegacyLock password', ...mailBody(user.name, 'We received a request to reset your password. This link works for 1 hour.', link, 'Reset password') })
}
const fireAndLog = (p) => p.catch((e) => console.error('Email failed:', e.message))

// ---------- middleware ----------
function requireAuth(req, res, next) {
  try {
    const { sub } = jwt.verify((req.headers.authorization ?? '').replace(/^Bearer /, ''), SECRET)
    const u = db.prepare('SELECT * FROM users WHERE id = ?').get(sub)
    if (!u) throw new Error('no user')
    req.user = u
    next()
  } catch { bad(res, 'Please log in again', 401) }
}
const requireVerified = (req, res, next) => (req.user.email_verified ? next() : bad(res, 'Verify your email first', 403))
const requireAdmin = (req, res, next) => (req.user.role === 'admin' ? next() : bad(res, 'Admins only', 403))

const app = express()
app.disable('x-powered-by')
app.use(cors({ origin: PROD ? FRONTEND_URL : true }))
app.use(express.json({ limit: '100kb' }))
const api = express.Router()
const authLimiter = rateLimit({ windowMs: 15 * 60e3, limit: 60, standardHeaders: true, legacyHeaders: false, message: { message: 'Too many attempts. Try again later.' } })
const mailLimiter = rateLimit({ windowMs: 15 * 60e3, limit: 10, standardHeaders: true, legacyHeaders: false, message: { message: 'Too many emails requested. Try again later.' } })

// ---------- auth ----------
api.post('/auth/register', mailLimiter, async (req, res) => {
  const name = str(req.body.name), email = str(req.body.email).toLowerCase(), password = String(req.body.password ?? '')
  if (!name || name.length > 100) return bad(res, 'Name is required')
  if (!EMAIL_RE.test(email)) return bad(res, 'Enter a valid email address')
  if (password.length < 8 || password.length > 128) return bad(res, 'Use 8 to 128 characters for the password')
  if (db.prepare('SELECT 1 FROM users WHERE email = ?').get(email)) return bad(res, 'That email is already registered', 409)
  const id = crypto.randomUUID(), role = email === ADMIN_EMAIL ? 'admin' : 'user'
  db.prepare('INSERT INTO users (id, name, email, password_hash, role, created_at) VALUES (?, ?, ?, ?, ?, ?)').run(id, name, email, await bcrypt.hash(password, 12), role, now())
  const user = db.prepare('SELECT * FROM users WHERE id = ?').get(id)
  fireAndLog(sendVerification(user))
  log(`New user registered: ${email}`)
  res.status(201).json({ token: sign(id), user: publicUser(user) })
})

api.post('/auth/login', authLimiter, async (req, res) => {
  const email = str(req.body.email).toLowerCase(), password = String(req.body.password ?? '')
  const u = db.prepare('SELECT * FROM users WHERE email = ?').get(email)
  if (!u || !(await bcrypt.compare(password, u.password_hash))) return bad(res, 'Invalid email or password', 400)
  res.json({ token: sign(u.id), user: publicUser(u) })
})

api.get('/auth/me', requireAuth, (req, res) => res.json(publicUser(req.user)))

api.post('/auth/verify-email', authLimiter, (req, res) => {
  const uid = consumeToken(req.body.token, 'verify')
  if (!uid) return bad(res, 'This verification link is invalid or has expired. Request a new one.')
  db.prepare('UPDATE users SET email_verified = 1 WHERE id = ?').run(uid)
  notify(uid, 'verification', 'Your email address is verified.')
  res.json({ message: 'Email verified' })
})

api.post('/auth/resend-verification', requireAuth, mailLimiter, (req, res) => {
  if (req.user.email_verified) return bad(res, 'Your email is already verified')
  fireAndLog(sendVerification(req.user))
  res.json({ message: 'Verification email sent' })
})

api.post('/auth/forgot-password', mailLimiter, (req, res) => {
  const u = db.prepare('SELECT * FROM users WHERE email = ?').get(str(req.body.email).toLowerCase())
  if (u) fireAndLog(sendReset(u))
  res.json({ message: 'If that email exists, a reset link is on its way.' }) // same answer either way
})

api.post('/auth/reset-password', authLimiter, async (req, res) => {
  const password = String(req.body.password ?? '')
  if (password.length < 8 || password.length > 128) return bad(res, 'Use 8 to 128 characters for the password')
  const uid = consumeToken(req.body.token, 'reset')
  if (!uid) return bad(res, 'This reset link is invalid or has expired. Request a new one.')
  db.prepare('UPDATE users SET password_hash = ? WHERE id = ?').run(await bcrypt.hash(password, 12), uid)
  res.json({ message: 'Password updated' })
})

// ---------- app data (needs a verified email) ----------
const data = express.Router()
data.use(requireAuth, requireVerified)

function crud(path, kind, fields, defaults, check) {
  const r = express.Router()
  r.get('/', (req, res) => res.json(listRecords(req.user.id, kind)))
  r.post('/', (req, res) => {
    const d = { ...defaults, ...pick(req.body, fields) }
    const err = check(d); if (err) return bad(res, err)
    res.status(201).json(addRecord(req.user.id, kind, d))
  })
  r.put('/:id', (req, res) => {
    const row = getRecord(req.user.id, kind, req.params.id); if (!row) return bad(res, 'Not found', 404)
    const d = { ...JSON.parse(row.data), ...pick(req.body, fields) }
    const err = check(d); if (err) return bad(res, err)
    db.prepare('UPDATE records SET data = ? WHERE id = ?').run(JSON.stringify(d), row.id)
    res.json({ id: row.id, ...d })
  })
  r.delete('/:id', (req, res) => {
    db.prepare('DELETE FROM records WHERE id = ? AND user_id = ? AND kind = ?').run(req.params.id, req.user.id, kind)
    res.status(204).end()
  })
  data.use(path, r)
}
const ASSET_STATUS = ['active', 'archived', 'pending_release', 'released']
crud('/assets', 'asset', ['name', 'category', 'description', 'status', 'beneficiaryIds'], { category: 'Other', status: 'active', beneficiaryIds: [] }, (d) =>
  !str(d.name) || String(d.name).length > 200 ? 'Name is required' : !ASSET_STATUS.includes(d.status) ? 'Invalid status' : !Array.isArray(d.beneficiaryIds) ? 'beneficiaryIds must be a list' : null)
crud('/beneficiaries', 'beneficiary', ['fullName', 'email', 'relationship'], { relationship: '', authStatus: 'invited' }, (d) =>
  !str(d.fullName) ? 'Full name is required' : !EMAIL_RE.test(str(d.email)) ? 'Enter a valid email address' : null)
data.post('/assets/:id/file', (_req, res) => bad(res, 'File upload is not built yet', 501))

data.get('/checkins', (req, res) => res.json(listRecords(req.user.id, 'checkin')))
data.post('/checkins', (req, res) => res.status(201).json(addRecord(req.user.id, 'checkin', { at: now(), method: 'manual' })))

const DEFAULT_CONDITIONS = { inactivityDays: 30, graceDays: 7, requireBeneficiaryVerification: true, requiredApprovals: 1 }
data.get('/conditions', (req, res) => res.json({ ...DEFAULT_CONDITIONS, ...(listRecords(req.user.id, 'conditions')[0] ?? {}), id: undefined }))
data.put('/conditions', (req, res) => {
  const c = { ...DEFAULT_CONDITIONS, ...pick(req.body, Object.keys(DEFAULT_CONDITIONS)) }
  if (!Number.isInteger(c.inactivityDays) || c.inactivityDays < 7) return bad(res, 'Inactivity period must be at least 7 days')
  if (!Number.isInteger(c.graceDays) || c.graceDays < 0) return bad(res, 'Grace period cannot be negative')
  if (!Number.isInteger(c.requiredApprovals) || c.requiredApprovals < 1) return bad(res, 'At least 1 approval is required')
  c.requireBeneficiaryVerification = !!c.requireBeneficiaryVerification
  db.prepare("DELETE FROM records WHERE user_id = ? AND kind = 'conditions'").run(req.user.id)
  addRecord(req.user.id, 'conditions', c)
  res.json(c)
})

data.get('/releases', (req, res) => res.json(listRecords(req.user.id, 'release')))
data.get('/notifications', (req, res) => res.json(listRecords(req.user.id, 'notification')))

const count = (sql) => db.prepare(sql).get().n
data.get('/admin/stats', requireAdmin, (_req, res) => res.json({
  users: count('SELECT COUNT(*) n FROM users'), assets: count("SELECT COUNT(*) n FROM records WHERE kind = 'asset'"), releaseRequests: count("SELECT COUNT(*) n FROM records WHERE kind = 'release'")
}))
data.get('/admin/logs', requireAdmin, (_req, res) => res.json(db.prepare("SELECT * FROM records WHERE kind = 'log' ORDER BY created_at DESC, rowid DESC LIMIT 100").all().map(rec)))

api.use(data)
app.use('/api/v1', api)
app.use('/api/v1', (_req, res) => bad(res, 'Not found', 404))
app.use((err, _req, res, _next) => { console.error(err); bad(res, 'Something went wrong', 500) })

app.listen(PORT, '0.0.0.0', (err) => {
  if (err) {
    console.error(err.code === 'EADDRINUSE' ? `Port ${PORT} is already in use by another program. Set a different PORT in backend/.env (for example 8001) and update VITE_API_URL in frontend/.env to match.` : err)
    process.exit(1)
  }
  console.log(`LegacyLock API on http://localhost:${PORT}/api/v1  (emails link to ${FRONTEND_URL})`)
})
