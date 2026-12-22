// src/services/api.ts
import axios from 'axios'
import { enableMock } from './mock'
import type { DigitalAsset, Beneficiary, CheckIn, ReleaseConditions, ReleaseRequest, AppNotification, User } from '@/types'
export const http = axios.create({ baseURL: import.meta.env.VITE_API_URL ?? '/api/v1', timeout: 15000 })
if (import.meta.env.VITE_USE_MOCK === 'true') enableMock(http)

// public endpoints: never send a token to them, and never auto-logout/redirect on their 401
const isAuthCall = (url?: string) => /\/auth\/(login|register|wallet|forgot-password|reset-password|verify-email)/.test(url ?? '')

// remove the token and any saved user data (keys that start with "ll_")
function clearSession() {
  Object.keys(localStorage)
    .filter((k) => k.startsWith('ll_'))
    .forEach((k) => localStorage.removeItem(k))
}

http.interceptors.request.use((c) => {
  const t = localStorage.getItem('ll_token')
  if (t && !isAuthCall(c.url)) c.headers.Authorization = `Bearer ${t}`
  return c
})
http.interceptors.response.use((r) => r, (e) => {
  const status = e.response?.status
  if (status === 401 && !isAuthCall(e.config?.url)) {
    clearSession()
    if (location.pathname !== '/login') location.href = '/login'
  }
  // keep the original status and response so callers can see the real error
  const err: any = new Error(e.response?.data?.message ?? e.response?.data?.detail ?? e.message ?? 'Request failed')
  err.status = status
  err.response = e.response
  return Promise.reject(err)
})
const get = <T>(u: string) => http.get<T>(u).then((r) => r.data)
export const authApi = {
  login: (b: { email: string; password: string }) => http.post<{ token: string; user: User }>('/auth/login', b).then((r) => r.data),
  register: (b: { name: string; email: string; password: string }) => http.post<{ token: string; user: User }>('/auth/register', b).then((r) => r.data),
  // get a single-use nonce for the wallet to sign
  walletNonce: (b: { address: string }) => http.post<{ nonce: string }>('/auth/wallet/nonce', b).then((r) => r.data),
  // sign in (or create the account) with a signed message from the wallet
  walletLogin: (b: { address: string; message: string; signature: string; nonce: string }) => http.post<{ token: string; user: User }>('/auth/wallet', b).then((r) => r.data),
  forgot: (email: string) => http.post('/auth/forgot-password', { email }),
  reset: (token: string, password: string) => http.post('/auth/reset-password', { token, password }),
  verifyEmail: (token: string) => http.post('/auth/verify-email', { token }),
  resendVerification: () => http.post('/auth/resend-verification'),
  me: () => get<User>('/auth/me')
}
export const assetsApi = {
  list: () => get<DigitalAsset[]>('/assets'),
  create: (a: Partial<DigitalAsset>) => http.post<DigitalAsset>('/assets', a).then((r) => r.data),
  update: (id: string, a: Partial<DigitalAsset>) => http.put<DigitalAsset>(`/assets/${id}`, a).then((r) => r.data),
  remove: (id: string) => http.delete(`/assets/${id}`),
  upload: (id: string, file: File) => { const f = new FormData(); f.append('file', file); return http.post(`/assets/${id}/file`, f) } // encrypted server-side
}
export const beneficiariesApi = {
  list: () => get<Beneficiary[]>('/beneficiaries'),
  create: (b: Partial<Beneficiary>) => http.post<Beneficiary>('/beneficiaries', b).then((r) => r.data),
  update: (id: string, b: Partial<Beneficiary>) => http.put<Beneficiary>(`/beneficiaries/${id}`, b).then((r) => r.data)
}
// NEW: list + create added so generic store code calling api.list()/api.create() works
export const checkinApi = {
  history: () => get<CheckIn[]>('/checkins'),
  list: () => get<CheckIn[]>('/checkins'),
  confirm: () => http.post<CheckIn>('/checkins').then((r) => r.data),
  create: () => http.post<CheckIn>('/checkins').then((r) => r.data)
}
export const releaseApi = {
  conditions: () => get<ReleaseConditions>('/conditions'),
  saveConditions: (c: ReleaseConditions) => http.put('/conditions', c),
  requests: () => get<ReleaseRequest[]>('/releases')
}
export const notificationsApi = { list: () => get<AppNotification[]>('/notifications') }
export const adminApi = { stats: () => get<{ users: number; assets: number; releaseRequests: number }>('/admin/stats'), logs: () => get<{ id: string; at: string; message: string }[]>('/admin/logs') }