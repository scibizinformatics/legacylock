import { computed, ref, shallowRef } from 'vue'
import { publicKeyToP2pkhCashAddress } from '@bitauth/libauth'
import {
  initiateDappRelay,
  type DappRelayResult,
} from '@wizardconnect/core'
import {
  DappConnectionManager,
  clearSession,
  loadSession,
} from '@wizardconnect/dapp'

const DEBUG = true

const PREFIX = (import.meta.env.VITE_BCH_PREFIX ?? 'bitcoincash') as
  | 'bitcoincash'
  | 'bchtest'
  | 'bchreg'
const RECEIVE = 0 

type WalletState = 'idle' | 'connecting' | 'connected' | 'disconnected'

const manager = shallowRef<DappConnectionManager | null>(null)
const relay = shallowRef<DappRelayResult | null>(null)
const state = ref<WalletState>('idle')
const address = ref<string | null>(null)
const walletName = ref<string | null>(null)
const uri = ref('')
const qrUri = ref('')
const error = ref<string | null>(null)

function log(...args: unknown[]) {
  if (DEBUG) console.log('[wc]', ...args)
}

function deriveAddress(mgr: DappConnectionManager) {
  const pubkey = mgr.getPubkey(RECEIVE, 0n)
  if (!pubkey) return
  address.value = publicKeyToP2pkhCashAddress({
    publicKey: pubkey,
    prefix: PREFIX,
  }).address
  walletName.value = mgr.walletName
  state.value = 'connected'
  log('address:', address.value)
}

function teardown(next: WalletState) {
  const oldManager = manager.value
  const oldRelay = relay.value
  manager.value = null
  relay.value = null
  address.value = null
  walletName.value = null
  uri.value = ''
  qrUri.value = ''
  state.value = next
  void oldManager?.destroy().finally(() => oldRelay?.cleanup())
}

function connect() {
  if (state.value === 'connecting' || state.value === 'connected') {
    log('connect ignored, state is', state.value)
    return
  }
  teardown('connecting')
  error.value = null

  const stored = loadSession()
  const saved = stored?.walletPublicKey && stored.paths?.length ? stored : null
  if (!saved) clearSession()

  try {
    const mgr = new DappConnectionManager(
      'LegacyLock',
      // use your real icon URL
      `${window.location.origin}${import.meta.env.BASE_URL}favicon.ico`,
    )

    mgr.on('walletready', () => {
      if (manager.value !== mgr) return
      log('wallet ready')
      deriveAddress(mgr)
    })
    mgr.on('disconnect', (reason, message) => {
      if (manager.value !== mgr) return
      log('disconnect:', reason, message)
      mgr.clearStoredSession()
      teardown('disconnected')
    })
    mgr.on('messagereceived', (m) => log('received:', m.action))
    mgr.on('messagesent', (m) => log('sent:', m.action))

    const r = initiateDappRelay(
      ({ client, status }) => {
        log('relay:', status.status, status.error ?? '')
        mgr.updateConnection(client, status)
        if (saved && status.status === 'connected') {
          queueMicrotask(() => {
            if (manager.value === mgr && !address.value) deriveAddress(mgr)
          })
        }
      },
      saved?.walletPublicKey
        ? {
            existingCredentials: {
              privateKey: saved.privateKey,
              secret: saved.secret,
              walletPublicKey: saved.walletPublicKey,
            },
          }
        : undefined,
    )
    manager.value = mgr
    relay.value = r
    mgr.attachRelay(r)
    uri.value = r.uri
    qrUri.value = r.qrUri
  } catch (e) {
    clearSession()
    teardown('idle')
    error.value = e instanceof Error ? e.message : 'Could not connect wallet.'
  }
}

function prewarm() {
  connect()
}

async function disconnect() {
  const mgr = manager.value
  if (!mgr) return
  mgr.clearStoredSession()
  try {
    if (address.value) await mgr.sendDisconnect('user logged out')
  } catch (e) {
    log('disconnect message not sent:', e)
  }
  if (manager.value === mgr) teardown('idle')
}

async function signLogin(nonce: string) {
  if (!address.value) throw new Error('Wallet not connected')
  // must match the backend
  const message = `Sign in to LegacyLock\nNonce: ${nonce}`
  return { address: address.value, message, signature: '' }
}

const connecting = computed(() => state.value === 'connecting')
const connected = computed(() => !!address.value)

export function useWallet() {
  return {
    address,
    error,
    connecting,
    connected,
    connect,
    prewarm,
    disconnect,
    signLogin,
    state,
    uri,
    qrUri,
    walletName,
  }
}