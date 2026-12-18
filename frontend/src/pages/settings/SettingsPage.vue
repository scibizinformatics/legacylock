<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { WizardConnectQRDialog } from '@paytaca/wizardconnect-vue'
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

function logout() {
  disconnect()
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

    <WizardConnectQRDialog
      :show="showQr && state === 'connecting'"
      :uri="uri ?? ''"
      :qrUri="qrUri ?? ''"
      :onClose="closeQr"
      title="Connect Paytaca wallet"
      subtitle="Scan this QR code with the Paytaca app"
    />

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