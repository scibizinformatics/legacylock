// frontend/src/composables/useWizardWallet.ts
// Connects the Paytaca wallet through WizardConnect (docs: https://docs.riftenlabs.com/wizardconnect/)
// Install the packages named in the docs:  npm i @wizardconnect/core @wizardconnect/dapp
import { ref } from 'vue'
import { initiateDappRelay } from '@wizardconnect/core'
import { DappConnectionManager, loadSession } from '@wizardconnect/dapp'

const RECEIVE = 0 // child index 0 = "receive" path (see docs: pubkey derivation)

const isMobile = () => /Android|iPhone|iPad|iPod/i.test(navigator.userAgent)
const toHex = (b: Uint8Array) => Array.from(b, (x) => x.toString(16).padStart(2, '0')).join('')

// the exact shape initiateDappRelay accepts for reconnecting (walletPublicKey must be a string)
type RelayOptions = NonNullable<Parameters<typeof initiateDappRelay>[1]>
type ExistingCredentials = NonNullable<RelayOptions['existingCredentials']>

// one session for the whole app
let manager: DappConnectionManager | null = null
let relay: ReturnType<typeof initiateDappRelay> | null = null

const uri = ref('')                       // wiz://?p=...&s=...  (QR code on desktop, deep link on mobile)
const status = ref<'idle' | 'waiting' | 'connected' | 'error'>('idle')
const walletName = ref('')
const publicKeyHex = ref('')              // first receive public key, hex
const error = ref('')

function readFirstPubkey() {
  const pk = manager?.getPubkey(RECEIVE, 0n)
  if (!pk) return false
  publicKeyHex.value = toHex(pk)
  status.value = 'connected'
  return true
}

function start(existing?: ExistingCredentials) {
  error.value = ''
  manager = new DappConnectionManager('LegacyLock')
  relay = initiateDappRelay(
    (payload) => manager!.updateConnection(payload.client, payload.status),
    existing ? { existingCredentials: existing } : undefined
  )
  manager.attachRelay(relay) // saves the session so a page reload or app switch can reconnect
  uri.value = relay.uri
  status.value = 'waiting'

  manager.on('walletready', (msg: { wallet_name?: string }) => {
    walletName.value = msg.wallet_name ?? 'Paytaca'
    readFirstPubkey()
  })
  manager.on('disconnect', (_reason: unknown, message?: string) => {
    status.value = 'idle'
    error.value = message ?? 'Wallet disconnected'
    relay?.cleanup()
  })

  // reconnecting: the saved xpubs are restored, so the key may already be available
  if (existing) readFirstPubkey()
}

export function useWizardWallet() {
  /** Call from your "Connect Paytaca" button. */
  function connect() {
    try {
      start()
      // Same phone: the dapp can't scan its own QR, so open the wiz:// link and let the wallet app handle it.
      if (isMobile()) window.location.href = uri.value
    } catch (e) {
      status.value = 'error'
      error.value = e instanceof Error ? e.message : 'Could not start the wallet connection'
    }
  }

  /** Call once on app start (e.g. in the Login page's onMounted) to resume after a reload or app switch. */
  function restore() {
    const session = loadSession()
    if (session?.walletPublicKey) start({ ...session, walletPublicKey: session.walletPublicKey })
  }

  async function disconnect() {
    manager?.clearStoredSession()
    await manager?.sendDisconnect('user logged out').catch(() => {})
    relay?.cleanup()
    manager = null
    relay = null
    status.value = 'idle'
    publicKeyHex.value = ''
    walletName.value = ''
    uri.value = ''
  }

  return { uri, status, walletName, publicKeyHex, error, connect, restore, disconnect, isMobile }
}