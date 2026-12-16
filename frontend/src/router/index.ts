import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores'
const pages = import.meta.glob('../pages/**/*.vue')
const P = (n: string) => pages[`../pages/${n}.vue`]
export const router = createRouter({ history: createWebHistory(), routes: [
  { path: '/', name: 'landing', component: P('landing/LandingPage') },
  { path: '/', component: () => import('@/layouts/AuthLayout.vue'), children: [
    { path: 'login', name: 'login', component: P('auth/LoginPage') }, { path: 'register', component: P('auth/RegisterPage') },
    { path: 'forgot-password', component: P('auth/AuthFlowPage'), meta: { flow: 'forgot' } },
    { path: 'reset-password', component: P('auth/AuthFlowPage'), meta: { flow: 'reset' } },
    { path: 'verify-email', component: P('auth/AuthFlowPage'), meta: { flow: 'verify' } },
    { path: 'connect-wallet', component: P('auth/AuthFlowPage'), meta: { flow: 'wallet' } } ] },
  { path: '/app', component: () => import('@/layouts/MainLayout.vue'), meta: { auth: true }, children: [
    { path: '', redirect: '/app/dashboard' },
    { path: 'dashboard', component: P('dashboard/DashboardPage') }, { path: 'vault', component: P('vault/VaultPage') },
    { path: 'beneficiaries', component: P('beneficiaries/BeneficiariesPage') }, { path: 'check-in', component: P('checkin/CheckInPage') },
    { path: 'conditions', component: P('releases/ConditionsPage') }, { path: 'releases', component: P('releases/ReleasesPage') },
    { path: 'notifications', component: P('notifications/NotificationsPage') }, { path: 'settings', component: P('settings/SettingsPage') },
    { path: 'admin', component: P('admin/AdminPage'), meta: { admin: true } } ] },
  { path: '/:pathMatch(.*)*', redirect: '/' } ] })
router.beforeEach(async (to) => {
  const auth = useAuthStore()
  if (to.meta.auth && !auth.isAuthenticated) return '/login'
  if (to.meta.auth) await auth.fetchMe().catch(() => auth.logout())
  if (to.meta.auth && !auth.isAuthenticated) return '/login'
  if (to.meta.auth && auth.user && !auth.user.emailVerified) return '/verify-email'
  if (to.meta.admin && !auth.isAdmin) return '/app/dashboard'
})
