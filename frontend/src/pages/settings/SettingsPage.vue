<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { copyToClipboard } from 'quasar'
import QRCode from 'qrcode'
import { useAuthStore } from '@/stores'
import { useWallet } from '@/composables/useWallet'

const auth = useAuthStore()
const router = useRouter()
const user = computed(() => auth.user)

// Wallet (Paytaca via WizardConnect)
const {
  address, error: walletError, connecting, connected,
  connect, disconnect, state, uri, qrUri, walletName,
} = useWallet()

// Saved address from your user, or the freshly connected wallet
const walletAddress = computed(() => address.value ?? user.value?.walletAddress ?? null)
const err = computed(() => walletError.value ?? '')

// QR dialog: only open it when the user clicks Connect/Reconnect,
// not on silent background reconnects
const showQr = ref(false)
const qrImage = ref('')
const copied = ref(false)
const isMobile = /Android|iPhone|iPad|iPod/i.test(navigator.userAgent)

watch(
  qrUri,
  async (value) => {
    copied.value = false
    qrImage.value = value ? await QRCode.toDataURL(value, { width: 260, margin: 2 }) : ''
  },
  { immediate: true },
)

async function copyLink() {
  await copyToClipboard(uri.value)
  copied.value = true
}

function startConnect() {
  showQr.value = true
  connect()
}

function closeQr() {
  showQr.value = false
  if (!connected.value) disconnect()
}

// close the dialog as soon as the wallet connects
watch(connected, (c) => {
  if (c) showQr.value = false
})

// Notification preferences: stored in this browser only (your backend has no field for them yet)
const KEY = 'legacylock:prefs'
const prefs = ref({ email: true, push: false, reminders: true })
try {
  const saved = localStorage.getItem(KEY)
  if (saved) prefs.value = { ...prefs.value, ...JSON.parse(saved) }
} catch { /* ignore */ }
watch(
  prefs,
  (v) => {
    try { localStorage.setItem(KEY, JSON.stringify(v)) } catch { /* ignore */ }
  },
  { deep: true },
)

async function logout() {
  await disconnect()
  auth.logout()
  router.push('/login')
}
</script>

<template>
  <div class="max-w-3xl space-y-5">
    <h1 class="text-2xl font-extrabold">Settings</h1>
    <div v-if="err" class="text-sm text-red-400">{{ err }}</div>

    <div class="ll-card space-y-4 p-5">
      <div class="font-semibold">Profile</div>
      <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <q-input :model-value="user?.name" filled dark readonly label="Name" />
        <q-input :model-value="user?.email" filled dark readonly label="Email">
          <template #append>
            <span
              class="rounded-full px-2 py-0.5 text-xs font-semibold"
              :class="user?.emailVerified ? 'bg-emerald-500/15 text-emerald-400' : 'bg-amber-500/15 text-amber-400'"
            >{{ user?.emailVerified ? 'Verified' : 'Not verified' }}</span>
          </template>
        </q-input>
      </div>
    </div>

    <div class="ll-card flex flex-wrap items-center gap-4 p-5">
      <div class="min-w-0 flex-1">
        <div class="font-semibold">Wallet</div>
        <div v-if="walletName && connected" class="text-xs opacity-60">{{ walletName }}</div>
        <div class="break-all text-sm opacity-60">
          {{ walletAddress ?? 'No wallet connected. Needed to release assets on-chain.' }}
        </div>
        <div v-if="connecting && showQr" class="text-xs opacity-60">
          Scan the QR code with the Paytaca app…
        </div>
      </div>
      <span
        class="rounded-full px-2.5 py-1 text-xs font-semibold"
        :class="walletAddress ? 'bg-emerald-500/15 text-emerald-400' : 'bg-amber-500/15 text-amber-400'"
      >{{ walletAddress ? 'Connected' : 'Not connected' }}</span>
      <q-btn
        v-if="!connected"
        no-caps
        outline
        :label="walletAddress ? 'Reconnect wallet' : 'Connect wallet'"
        :loading="connecting && showQr"
        @click="startConnect()"
      />
      <q-btn v-else no-caps outline label="Disconnect" @click="disconnect()" />
    </div>

    <q-dialog :model-value="showQr && state === 'connecting'" persistent backdrop-filter="blur(6px)">
      <q-card class="wc-card">
        <div class="ll-grad wc-head text-white">
          <q-icon name="account_balance_wallet" size="32px" />
          <div class="text-h6">Connect Paytaca wallet</div>
          <div class="text-caption">Scan this QR code with the Paytaca app</div>
          <q-btn flat round dense icon="close" aria-label="Cancel" class="wc-close" @click="closeQr" />
        </div>

        <q-card-section class="column items-center q-gutter-y-md">
          <div class="wc-qr">
            <img v-if="qrImage" :src="qrImage" alt="WizardConnect QR code" />
            <q-spinner v-else size="48px" color="primary" />
          </div>

          <div v-if="uri" class="wc-link full-width">
            <span class="ellipsis">{{ uri }}</span>
            <q-btn flat round dense :icon="copied ? 'check' : 'content_copy'" aria-label="Copy link" @click="copyLink" />
          </div>

          <q-btn v-if="isMobile && uri" no-caps unelevated label="Open Paytaca" icon="open_in_new" :href="uri" class="ll-grad text-white full-width" />
        </q-card-section>
      </q-card>
    </q-dialog>

    <div class="ll-card space-y-2 p-5">
      <div class="font-semibold">Notification preferences</div>
      <div><q-toggle v-model="prefs.email" label="Email alerts" /></div>
      <div><q-toggle v-model="prefs.push" label="Push alerts" /></div>
      <div><q-toggle v-model="prefs.reminders" label="Check-in reminders" /></div>
      <div class="text-xs opacity-60">Saved on this device.</div>
    </div>

    <div class="ll-card flex flex-wrap items-center gap-4 p-5">
      <div class="flex-1">
        <div class="font-semibold">Session</div>
        <div class="text-sm opacity-60">Sign out of LegacyLock on this device.</div>
      </div>
      <q-btn no-caps outline label="Log out" @click="logout" />
    </div>
  </div>
</template>

<style scoped>
.wc-card { width: 340px; max-width: 92vw; border-radius: 20px; overflow: hidden; background: #111731; color: #fff; border: 1px solid rgba(255, 255, 255, 0.1); }
.wc-head { position: relative; text-align: center; padding: 20px 40px 16px; }
.wc-close { position: absolute; top: 8px; right: 8px; }
.wc-qr { display: grid; place-items: center; width: 260px; height: 260px; max-width: 100%; padding: 10px; background: #fff; border-radius: 16px; }
.wc-qr img { width: 100%; }
.wc-link { display: flex; align-items: center; gap: 8px; min-width: 0; padding: 6px 8px 6px 12px; border-radius: 10px; background: rgba(255, 255, 255, 0.07); font: 12px monospace; }
.wc-link span { flex: 1; min-width: 0; }
</style>