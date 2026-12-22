<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { copyToClipboard } from 'quasar'
import QRCode from 'qrcode'
import { loadSession } from '@wizardconnect/dapp'
import { useWallet } from '@/composables/useWallet'
import { useWalletLogin } from '@/composables/useWalletLogin'

const { start, cancel, busy, signingIn, error, isMobile, state, uri, qrUri } = useWalletLogin()

const qrImage = ref('')
const copied = ref(false)
// the dialog stays hidden until the user taps Connect
const opened = ref(false)
const showDialog = computed(
  () => signingIn.value || (opened.value && state.value === 'connecting'),
)

// prepare the QR code early (skipped if a saved session would ask to sign at once)
const { prewarm } = useWallet()
onMounted(() => {
  if (!loadSession()?.walletPublicKey) prewarm()
})

function open() {
  opened.value = true
  start()
}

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
</script>

<template>
  <div class="space-y-4">
    <h1 class="text-xl font-bold">Log in</h1>
    <p class="text-sm opacity-70">Connect your Paytaca wallet to sign in.</p>
    <q-btn no-caps unelevated label="Connect Paytaca wallet" icon="account_balance_wallet" :loading="signingIn || (opened && busy)" class="ll-grad text-white w-full" @click="open" />
    <div v-if="error" class="text-red-300 text-sm" role="alert">{{ error }}</div>

    <q-dialog :model-value="showDialog" persistent backdrop-filter="blur(6px)">
      <q-card class="wc-card">
        <div class="ll-grad wc-head text-white">
          <q-icon name="account_balance_wallet" size="32px" />
          <div class="text-h6">Connect Paytaca wallet</div>
          <div class="text-caption">{{ signingIn ? 'Approve the sign-in request' : 'Scan the QR code with the Paytaca app' }}</div>
          <q-btn flat round dense icon="close" aria-label="Cancel" class="wc-close" @click="cancel" />
        </div>

        <q-card-section v-if="signingIn" class="column items-center q-gutter-y-md">
          <q-spinner size="48px" color="primary" />
          <div class="text-center">Open Paytaca and approve the request.</div>
          <q-btn no-caps flat label="Cancel and use a new QR code" class="full-width" @click="cancel" />
        </q-card-section>

        <q-card-section v-else class="column items-center q-gutter-y-md">
          <div class="wc-qr">
            <img v-if="qrImage" :src="qrImage" alt="WizardConnect QR code" />
            <q-spinner v-else size="48px" color="primary" />
          </div>

          <div v-if="uri" class="wc-link full-width">
            <span class="ellipsis">{{ uri }}</span>
            <q-btn flat round dense :icon="copied ? 'check' : 'content_copy'" aria-label="Copy link" @click="copyLink" />
          </div>

          <q-btn v-if="isMobile && uri" no-caps unelevated label="Open Paytaca" icon="open_in_new" :href="uri" class="ll-grad text-white full-width" />

          <div class="row items-center q-gutter-x-sm text-caption">
            <q-spinner-dots size="20px" />
            <span>Waiting for your wallet…</span>
          </div>
        </q-card-section>
      </q-card>
    </q-dialog>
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