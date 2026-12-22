import { ref } from 'vue'
import { initiateDappRelay } from '@wizardconnect/core'
import { DappConnectionManager, loadSession } from '@wizardconnect/dapp'

const RECEIVE = 0 

const isMobile = () => /Android|iPhone|iPad|iPod/i.test(navigator.userAgent)
const toHex = (b: Uint8Array) => Array.from(b, (x) => x.toString(16).padStart(2, '0')).join('')

type RelayOptions = NonNullable<Parameters<typeof initiateDappRelay>[1]>
type ExistingCredentials = NonNullable<RelayOptions['existingCredentials']>

let manager: DappConnectionManager | null = null
let relay: ReturnType<typeof initiateDappRelay> | null = null

const uri = ref('')                       
const status = ref<'idle' | 'waiting' | 'connected' | 'error'>('idle')
const walletName = ref('')
const publicKeyHex = ref('')              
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
  manager.attachRelay(relay) 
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

  if (existing) readFirstPubkey()
}

export function useWizardWallet() {
  function connect() {
    try {
      start()
      if (isMobile()) window.location.href = uri.value
    } catch (e) {
      status.value = 'error'
      error.value = e instanceof Error ? e.message : 'Could not start the wallet connection'
    }
  }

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