import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores'
const pages = import.meta.glob('../pages/**/*.vue')
const P = (n: string) => pages[`../pages/${n}.vue`]
export const router = createRouter({ history: createWebHistory(), routes: [
  { path: '/', name: 'landing', component: P('landing/LandingPage') },
  { path: '/', component: () => import('@/layouts/AuthLayout.vue'), children: [
    { path: 'login', name: 'login', component: P('auth/LoginPage') } ] },
  // public page: a beneficiary opens the emailed invitation link here (no login needed)
  { path: '/accept-invite', name: 'accept-invite', component: P('auth/AcceptInvitePage') },
  // email flows are gone: wallet is the only way in
  { path: '/register', redirect: '/login' },
  { path: '/forgot-password', redirect: '/login' },
  { path: '/reset-password', redirect: '/login' },
  { path: '/verify-email', redirect: '/login' },
  { path: '/connect-wallet', redirect: '/login' },
  { path: '/app', component: () => import('@/layouts/MainLayout.vue'), meta: { auth: true }, children: [
    { path: '', redirect: '/app/dashboard' },
    { path: 'dashboard', component: P('dashboard/DashboardPage') }, { path: 'vault', component: P('vault/VaultPage') },
    { path: 'beneficiaries', component: P('beneficiaries/BeneficiariesPage') }, { path: 'check-in', component: P('checkin/CheckInPage') },
    { path: 'conditions', component: P('releases/ConditionsPage') }, { path: 'releases', component: P('releases/ReleasesPage') },
    { path: 'claims', component: P('claims/ClaimsPage') },
    { path: 'notifications', component: P('notifications/NotificationsPage') }, { path: 'settings', component: P('settings/SettingsPage') },
    { path: 'admin', component: P('admin/AdminPage'), meta: { admin: true } } ] },
  { path: '/:pathMatch(.*)*', redirect: '/' } ] })
router.beforeEach(async (to) => {
  const auth = useAuthStore()
  // already signed in: skip the login page
  if (auth.isAuthenticated && to.path === '/login') return '/app/dashboard'
  if (to.meta.auth && !auth.isAuthenticated) return '/login'
  if (to.meta.auth) await auth.fetchMe().catch(() => auth.logout())
  if (to.meta.auth && !auth.isAuthenticated) return '/login'
  if (to.meta.admin && !auth.isAdmin) return '/app/dashboard'
})