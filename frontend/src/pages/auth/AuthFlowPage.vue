<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { authApi } from '@/services/api'
import { useWallet } from '@/composables/useWallet'
import { useAuthStore } from '@/stores'
const flow = useRoute().meta.flow as string, token = String(useRoute().query.token ?? '')
const email = ref(''), pw = ref(''), msg = ref(''), err = ref(''), busy = ref(false), wallet = useWallet()
const auth = useAuthStore(), done = ref(false)
async function run(fn: () => Promise<unknown>, ok: string) { busy.value = true; err.value = ''; try { await fn(); msg.value = ok } catch (e: any) { err.value = e.message } finally { busy.value = false } }
async function verify() { await run(async () => { await authApi.verifyEmail(token); done.value = true; if (auth.user) auth.user.emailVerified = true }, 'Email verified.') }
const resend = () => run(() => authApi.resendVerification(), 'Verification email sent. Check your inbox.')
onMounted(() => { if (flow === 'verify' && token) verify() })
</script>
<template><div class="space-y-3">
  <template v-if="flow === 'forgot'"><h1 class="text-xl font-bold">Reset your password</h1><q-input v-model="email" label="Email" filled />
    <q-btn label="Send reset link" :loading="busy" no-caps class="ll-grad text-white w-full" @click="run(() => authApi.forgot(email), 'If that email exists, a reset link is on its way.')" /></template>
  <template v-else-if="flow === 'reset'"><h1 class="text-xl font-bold">Choose a new password</h1><q-input v-model="pw" type="password" label="New password" filled :rules="[v => v.length >= 8 || 'Use at least 8 characters']" />
    <q-btn label="Save password" :loading="busy" no-caps class="ll-grad text-white w-full" @click="run(() => authApi.reset(token, pw), 'Password updated. You can log in now.')" /></template>
  <template v-else-if="flow === 'verify'"><h1 class="text-xl font-bold">Verify your email</h1>
    <p v-if="token && busy" class="opacity-70 text-sm">Verifying your email…</p>
    <p v-else-if="!token" class="opacity-70 text-sm">We sent a verification link to <b>{{ auth.user?.email ?? 'your email address' }}</b>. Open it to finish setting up your account.</p>
    <q-btn v-if="done" :to="auth.isAuthenticated ? '/app/dashboard' : '/login'" :label="auth.isAuthenticated ? 'Go to dashboard' : 'Log in'" no-caps class="ll-grad text-white w-full" />
    <q-btn v-else-if="auth.isAuthenticated" label="Resend email" :loading="busy" no-caps outline class="w-full" @click="resend" /></template>
  <template v-else><h1 class="text-xl font-bold">Connect a wallet</h1><q-btn label="Connect wallet" :loading="wallet.connecting.value" no-caps class="ll-grad text-white w-full" @click="wallet.connect()" />
    <div v-if="wallet.address.value" class="text-sm break-all">Connected: {{ wallet.address.value }}</div><div v-if="wallet.error.value" class="text-red-300 text-sm">{{ wallet.error.value }}</div></template>
  <div v-if="msg" class="text-green-300 text-sm" role="status">{{ msg }}</div><div v-if="err" class="text-red-300 text-sm" role="alert">{{ err }}</div>
  <router-link to="/login" class="text-sm block">Back to log in</router-link></div></template>
