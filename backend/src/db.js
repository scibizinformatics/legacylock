import { DatabaseSync } from 'node:sqlite' // built into Node 22.13+, no native build needed
import { mkdirSync } from 'node:fs'
import { dirname } from 'node:path'

const file = process.env.DB_FILE ?? 'data/legacylock.db'
mkdirSync(dirname(file), { recursive: true })
export const db = new DatabaseSync(file)
db.exec('PRAGMA journal_mode = WAL; PRAGMA foreign_keys = ON;')
db.exec(`
CREATE TABLE IF NOT EXISTS users (
  id TEXT PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL,
  role TEXT NOT NULL DEFAULT 'user', wallet_address TEXT, email_verified INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tokens (
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  type TEXT NOT NULL, hash TEXT NOT NULL, expires_at INTEGER NOT NULL, used INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS tokens_hash ON tokens(hash);
-- assets, beneficiaries, check-ins, notifications, releases, conditions and logs all live here
CREATE TABLE IF NOT EXISTS records (
  id TEXT PRIMARY KEY, user_id TEXT, kind TEXT NOT NULL, data TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS records_user_kind ON records(user_id, kind);
`)
