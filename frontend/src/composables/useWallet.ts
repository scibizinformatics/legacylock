// src/composables/useWallet.ts
import { computed, effectScope, ref, watch } from 'vue'
import { useWizardConnect } from '@paytaca/wizardconnect-vue'
import { publicKeyToP2pkhCashAddress } from '@bitauth/libauth'

// set to false once the connection works
const DEBUG = true

// 'bitcoincash' = mainnet, 'bchtest' = chipnet/testnet
const PREFIX = (import.meta.env.VITE_BCH_PREFIX ?? 'bitcoincash') as
  | 'bitcoincash'
  | 'bchtest'
  | 'bchreg'
const RECEIVE = 0 // BCH convention: 0 = receive, 1 = change

function create() {
  const address = ref<string | null>(null)
  const localError = ref<string | null>(null)

  const wc = useWizardConnect({
    dappName: 'LegacyLock',
    dappIcon: `${window.location.origin}${import.meta.env.BASE_URL}favicon.ico`, // use your real icon URL
  })

  if (DEBUG) {
    watch(wc.state, (s) => console.log('[wc] state:', s), { immediate: true })
    watch(wc.error, (e) => {
      if (e) console.error('[wc] error:', e)
    })
  }

  function deriveAddress(m: any, why = '') {
    if (!m) return
    const has = m.hasPath(RECEIVE)
    if (DEBUG) console.log('[wc] derive', why, '| hasPath:', has)
    if (!has) return
    const pubkey = m.getPubkey(RECEIVE, 0n)
    if (DEBUG) console.log('[wc] pubkey:', pubkey ? 'ok' : 'missing')
    if (!pubkey) return
    address.value = publicKeyToP2pkhCashAddress({
      publicKey: pubkey,
      prefix: PREFIX,
    }).address
    if (DEBUG) console.log('[wc] address:', address.value)
  }

  // attach listeners once per manager
  const seen = new WeakSet<object>()
  watch(
    wc.manager,
    (m: any) => {
      if (!m || seen.has(m)) return
      seen.add(m)
      if (DEBUG) {
        console.log('[wc] manager created')
        m.addListener('messagereceived', (x: any) =>
          console.log('[wc] received:', x?.action),
        )
        m.addListener('messagesent', (x: any) =>
          console.log('[wc] sent:', x?.action),
        )
        m.addListener('reconnecting', () => console.log('[wc] reconnecting'))
      }
      m.addListener('walletready', () => deriveAddress(m, 'walletready'))
      m.addListener('disconnect', (reason: unknown, message?: string) => {
        if (DEBUG) console.log('[wc] disconnect:', reason, message)
        address.value = null
      })
      deriveAddress(m, 'manager ready') // a restored session may already have the xpub
    },
    { immediate: true },
  )

  watch(wc.state, (s) => {
    if (s === 'connected') deriveAddress(wc.manager.value, 'state connected')
    if (s === 'idle' || s === 'disconnected') address.value = null
  })

  const error = computed(() => localError.value ?? wc.error.value ?? null)
  const connecting = computed(() => wc.state.value === 'connecting')
  const connected = computed(() => !!address.value)

  function connect() {
    // don't start a second session while one is starting or active
    if (wc.state.value === 'connecting' || wc.state.value === 'connected') {
      if (DEBUG) console.log('[wc] connect ignored, state is', wc.state.value)
      return
    }
    localError.value = null
    try {
      wc.connect()
    } catch (e: any) {
      localError.value = e?.message ?? 'Could not connect wallet.'
    }
  }

  function disconnect() {
    address.value = null
    // nothing to close if there's no active session
    if (wc.state.value === 'idle' || wc.state.value === 'disconnected') return
    try {
      wc.disconnect()
    } catch (e) {
      // socket may already be closing, safe to ignore
      if (DEBUG) console.warn('[wc] disconnect ignored:', e)
    }
  }

  return {
    address,
    error,
    connecting,
    connected,
    connect,
    disconnect,
    state: wc.state,
    uri: wc.uri,
    qrUri: wc.qrUri,
    walletName: wc.walletName,
  }
}

// one shared connection for the whole app
let shared: ReturnType<typeof create> | null = null
export function useWallet() {
  if (!shared) shared = effectScope(true).run(create)!
  return shared
}