import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { authApi } from '@/services/api'
import type { User } from '@/types'
export const useAuthStore = defineStore('auth', () => {
  const user = ref<User | null>(null), token = ref(localStorage.getItem('ll_token')), loading = ref(false), error = ref<string | null>(null)
  const isAuthenticated = computed(() => !!token.value), isAdmin = computed(() => user.value?.role === 'admin')
  async function run(fn: () => Promise<{ token: string; user: User }>) {
    loading.value = true; error.value = null
    try { const r = await fn(); token.value = r.token; user.value = r.user; localStorage.setItem('ll_token', r.token) }
    catch (e: any) { error.value = e.message; throw e } finally { loading.value = false }
  }
  const login = (b: { email: string; password: string }) => run(() => authApi.login(b))
  const register = (b: { name: string; email: string; password: string }) => run(() => authApi.register(b))
  // sign in (or create the account) by proving ownership of the Paytaca wallet
  const loginWithWallet = (
    address: string,
    sign: (nonce: string) => Promise<{ message: string; signature: string }>,
  ) => run(async () => {
    const { nonce } = await authApi.walletNonce({ address })
    const { message, signature } = await sign(nonce)
    return authApi.walletLogin({ address, message, signature, nonce })
  })
  async function fetchMe() { if (token.value && !user.value) user.value = await authApi.me() }
  function logout() { token.value = null; user.value = null; localStorage.removeItem('ll_token') }
  return { user, token, loading, error, isAuthenticated, isAdmin, login, register, loginWithWallet, fetchMe, logout }
})