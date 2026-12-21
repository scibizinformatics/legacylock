// src/composables/useWalletLogin.ts
import { computed, effectScope, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores'
import { useWallet } from '@/composables/useWallet'

// shared across the whole app (outside the function on purpose)
const signingIn = ref(false)
const loginError = ref<string | null>(null)
let scope: ReturnType<typeof effectScope> | null = null

// true on a phone or tablet: the QR code can't be scanned by the same device
const isMobile = () => /Android|iPhone|iPad|iPod/i.test(navigator.userAgent)

// Connect Paytaca (WizardConnect) -> sign in -> go to the dashboard
export function useWalletLogin() {
  const auth = useAuthStore()
  const router = useRouter()
  const wallet = useWallet()

  async function signIn(addr: string) {
    if (auth.isAuthenticated || signingIn.value) return
    signingIn.value = true
    loginError.value = null
    try {
      await auth.loginWithWallet(addr)
      router.push('/app/dashboard')
    } catch (e: any) {
      // keep the wallet session alive so the real error can be seen and retried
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

  // one watcher for the whole app. It lives in its own scope, so it
  // survives when the page that created it unmounts.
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

  // Phone: open the Paytaca app through the wiz:// link (deep link).
  // If the link isn't ready yet, wait for it, then open it.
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
      signIn(wallet.address.value) // also used for retry
      return
    }
    if (state === 'idle' || state === 'disconnected') wallet.connect()
    // if already connecting (prewarmed), the session is ready: just open the wallet on a phone.
    // after the user approves in Paytaca and comes back, the watcher above signs in.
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
    error,
    isMobile: isMobile(),
    state: wallet.state,
    uri: wallet.uri,
    qrUri: wallet.qrUri,
  }
}