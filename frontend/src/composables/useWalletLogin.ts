import { computed, effectScope, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores'
import { useWallet } from '@/composables/useWallet'


const signingIn = ref(false)
const loginError = ref<string | null>(null)
let scope: ReturnType<typeof effectScope> | null = null

const isMobile = () => /Android|iPhone|iPad|iPod/i.test(navigator.userAgent)

export function useWalletLogin() {
  const auth = useAuthStore()
  const router = useRouter()
  const wallet = useWallet()

  async function signIn(addr: string) {
    if (auth.isAuthenticated || signingIn.value) return
    signingIn.value = true
    loginError.value = null
    try {
      await auth.loginWithWallet(addr, wallet.signLogin)
      router.push('/app/dashboard')
    } catch (e: any) {
      if (wallet.state.value !== 'connected') return 
      console.error('[login] failed:', e?.status ?? e?.response?.status, e?.response?.data ?? e)
      loginError.value =
        e?.response?.data?.detail ??
        e?.response?.data?.message ??
        e?.message ??
        'Login failed.'
    } finally {
      signingIn.value = false
    }
  }

  if (!scope) {
    scope = effectScope(true)
    scope.run(() => {
      watch(
        [wallet.address, wallet.state],
        ([addr, state]) => {
          if (addr && state === 'connected') signIn(addr)
        },
        { immediate: true },
      )
    })
  }

  function openWallet() {
    const go = () => {
      const link = wallet.uri.value
      if (link) window.location.href = link
    }
    if (wallet.uri.value) return go()
    const stop = watch(wallet.uri, (u) => {
      if (u) {
        stop()
        go()
      }
    })
  }

  function start() {
    loginError.value = null
    const state = wallet.state.value
    if (wallet.address.value && state === 'connected') {
      signIn(wallet.address.value) 
      return
    }
    if (state === 'idle' || state === 'disconnected') wallet.connect()
    if (isMobile()) openWallet()
  }

  function cancel() {
    loginError.value = null
    wallet.disconnect()
  }

  const busy = computed(
    () => wallet.connecting.value || signingIn.value || auth.loading,
  )
  const error = computed(
    () => loginError.value ?? auth.error ?? wallet.error.value ?? null,
  )

  return {
    start,
    cancel,
    busy,
    signingIn,
    error,
    isMobile: isMobile(),
    state: wallet.state,
    uri: wallet.uri,
    qrUri: wallet.qrUri,
  }
}