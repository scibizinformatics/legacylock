// MOCK DATA — development only. Enabled by VITE_USE_MOCK=true; never ships with real backend.
import type { AxiosInstance } from 'axios'
const now = Date.now(), day = 864e5
const db: Record<string, unknown> = {
  '/assets': [{ id:'a1', name:'Ledger recovery phrase', category:'Crypto', status:'active', beneficiaryIds:['b1'] },{ id:'a2', name:'Family photo archive', category:'Documents', status:'active', beneficiaryIds:['b1','b2'] }],
  '/beneficiaries': [{ id:'b1', fullName:'Ana Reyes', email:'ana@example.com', relationship:'Sister', authStatus:'verified' },{ id:'b2', fullName:'Ben Cruz', email:'ben@example.com', relationship:'Friend', authStatus:'invited' }],
  '/checkins': [{ id:'c1', at:new Date(now - 3*day).toISOString(), method:'manual' }],
  '/conditions': { inactivityDays:30, graceDays:7, requireBeneficiaryVerification:true, requiredApprovals:1 },
  '/releases': [{ id:'r1', assetId:'a1', beneficiaryId:'b1', status:'verifying', createdAt:new Date(now - day).toISOString() }],
  '/notifications': [{ id:'n1', type:'checkin', message:'Check in within 27 days to keep your assets locked.', read:false, at:new Date().toISOString() }],
  '/admin/stats': { users: 128, assets: 412, releaseRequests: 9 }
}
export function enableMock(api: AxiosInstance) {
  api.defaults.adapter = async (config) => {
    const url = (config.url ?? '').replace(/\?.*/, '')
    if (url === '/auth/login' || url === '/auth/register') return ok(config, { token:'mock-token', user:{ id:'u1', name:'Demo User', email:'demo@legacylock.app', role:'admin', emailVerified:true } })
    if (url === '/auth/me') return ok(config, { id:'u1', name:'Demo User', email:'demo@legacylock.app', role:'admin', emailVerified:true })
    if (url === '/checkins' && config.method === 'post') return ok(config, { id:'c'+Date.now(), at:new Date().toISOString(), method:'manual' })
    return ok(config, db[url] ?? {})
  }
}
const ok = (config: any, data: unknown) => Promise.resolve({ data, status:200, statusText:'OK', headers:{}, config })
