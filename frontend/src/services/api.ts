import axios from 'axios'
import { enableMock } from './mock'
import type { DigitalAsset, Beneficiary, CheckIn, ReleaseConditions, ReleaseRequest, AppNotification, User } from '@/types'
export const http = axios.create({ baseURL: import.meta.env.VITE_API_URL ?? '/api/v1', timeout: 15000 })
if (import.meta.env.VITE_USE_MOCK === 'true') enableMock(http)
http.interceptors.request.use((c) => { const t = localStorage.getItem('ll_token'); if (t) c.headers.Authorization = `Bearer ${t}`; return c })
http.interceptors.response.use((r) => r, (e) => {
  if (e.response?.status === 401) { localStorage.removeItem('ll_token'); if (location.pathname !== '/login') location.href = '/login' }
  return Promise.reject(new Error(e.response?.data?.message ?? e.message ?? 'Request failed'))
})
const get = <T>(u: string) => http.get<T>(u).then((r) => r.data)
export const authApi = {
  login: (b: { email: string; password: string }) => http.post<{ token: string; user: User }>('/auth/login', b).then((r) => r.data),
  register: (b: { name: string; email: string; password: string }) => http.post<{ token: string; user: User }>('/auth/register', b).then((r) => r.data),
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
export const checkinApi = { history: () => get<CheckIn[]>('/checkins'), confirm: () => http.post<CheckIn>('/checkins').then((r) => r.data) }
export const releaseApi = {
  conditions: () => get<ReleaseConditions>('/conditions'),
  saveConditions: (c: ReleaseConditions) => http.put('/conditions', c),
  requests: () => get<ReleaseRequest[]>('/releases')
}
export const notificationsApi = { list: () => get<AppNotification[]>('/notifications') }
export const adminApi = { stats: () => get<{ users: number; assets: number; releaseRequests: number }>('/admin/stats'), logs: () => get<{ id: string; at: string; message: string }[]>('/admin/logs') }
