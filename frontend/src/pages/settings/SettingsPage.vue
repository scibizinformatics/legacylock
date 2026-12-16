<script setup lang="ts">
import { reactive } from 'vue'
import { useAuthStore } from '@/stores'
import { useWallet } from '@/composables/useWallet'
const auth = useAuthStore(), w = useWallet(), pw = reactive({ current: '', next: '' }), prefs = reactive({ email: true, push: false, reminders: true })
</script>
<template><div class="space-y-5 max-w-xl"><h1 class="text-2xl font-extrabold">Settings</h1>
  <div class="ll-card p-5 space-y-2"><div class="font-semibold">Profile</div><q-input :model-value="auth.user?.name" label="Name" filled readonly /><q-input :model-value="auth.user?.email" label="Email" filled readonly /></div>
  <q-form class="ll-card p-5 space-y-2" @submit.prevent><div class="font-semibold">Password</div><q-input v-model="pw.current" type="password" label="Current password" filled /><q-input v-model="pw.next" type="password" label="New password" filled :rules="[v => v.length >= 8 || 'Use at least 8 characters']" /><q-btn type="submit" label="Update password" no-caps class="ll-grad text-white" /></q-form>
  <div class="ll-card p-5 space-y-2"><div class="font-semibold">Wallet</div><div class="text-sm break-all opacity-70">{{ w.address.value ?? auth.user?.walletAddress ?? 'No wallet connected' }}</div><q-btn label="Connect wallet" no-caps outline @click="w.connect()" /><div v-if="w.error.value" class="text-red-300 text-sm">{{ w.error.value }}</div></div>
  <div class="ll-card p-5"><div class="font-semibold mb-2">Notification preferences</div><q-toggle v-model="prefs.email" label="Email alerts" /><q-toggle v-model="prefs.push" label="Push alerts" /><q-toggle v-model="prefs.reminders" label="Check-in reminders" /></div></div></template>
