<script setup lang="ts">
import { WizardConnectQRDialog } from '@paytaca/wizardconnect-vue'
import { useWalletLogin } from '@/composables/useWalletLogin'
const { start, cancel, busy, error, state, uri, qrUri } = useWalletLogin()
</script>
<template><div class="space-y-4"><h1 class="text-xl font-bold">Log in</h1>
  <p class="text-sm opacity-70">Connect your Paytaca wallet to sign in. No email or password needed.</p>
  <q-btn no-caps unelevated label="Connect Paytaca wallet" icon="account_balance_wallet" :loading="busy" class="ll-grad text-white w-full" @click="start()" />
  <div v-if="error" class="text-red-300 text-sm" role="alert">{{ error }}</div>
  <WizardConnectQRDialog :show="state === 'connecting'" :uri="uri ?? ''" :qrUri="qrUri ?? ''" :onClose="cancel" title="Connect Paytaca wallet" subtitle="Scan this QR code with the Paytaca app" /></div></template>