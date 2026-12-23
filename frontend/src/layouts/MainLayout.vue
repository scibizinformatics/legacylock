<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores'
import { useWallet } from '@/composables/useWallet'

const auth = useAuthStore(), router = useRouter(), drawer = ref(true)
// created here so the saved Paytaca session is restored on every /app page
const wallet = useWallet()

const nav = [
  ['dashboard', 'space_dashboard', 'Dashboard'],
  ['vault', 'inventory_2', 'Digital vault'],
  ['beneficiaries', 'group', 'Beneficiaries'],
  ['check-in', 'verified', 'Check-in'],
  ['conditions', 'tune', 'Release conditions'],
  ['releases', 'key', 'Releases'],
  ['claims', 'redeem', 'Claims'],
  ['notifications', 'notifications', 'Notifications'],
  ['settings', 'settings', 'Settings']
]

// bitcoincash:qz4k…8k4f -> qz4k…8k4f
const shortAddress = computed(() => {
  const a = wallet.address.value ?? auth.user?.walletAddress
  if (!a) return null
  const body = a.replace(/^.*:/, '')
  return `${body.slice(0, 6)}…${body.slice(-4)}`
})

function out() {
  wallet.disconnect()
  auth.logout()
  router.push('/login')
}
</script>

<template>
  <q-layout view="lHh Lpr lFf" class="bg-ink">
    <q-header class="bg-navy-900 border-b border-navy-700">
      <q-toolbar>
        <q-btn flat dense icon="menu" aria-label="Toggle menu" @click="drawer = !drawer" />
        <q-toolbar-title class="font-extrabold flex items-center gap-2">
          <q-icon name="lock" size="20px" class="text-accent-violet" />
          LegacyLock
        </q-toolbar-title>

        <router-link
          to="/app/settings"
          class="mr-3 inline-flex items-center gap-2 rounded-full px-3 py-1 text-xs font-semibold no-underline"
          :class="shortAddress ? 'bg-emerald-500/15 text-emerald-400' : 'bg-amber-500/15 text-amber-400'"
          :aria-label="shortAddress ? 'Wallet connected' : 'Wallet not connected'"
        >
          <span class="inline-block h-2 w-2 rounded-full" :class="shortAddress ? 'bg-emerald-400' : 'bg-amber-400'" />
          <q-icon name="account_balance_wallet" size="16px" />
          <span class="gt-xs">{{ shortAddress ? `Paytaca · ${shortAddress}` : 'Wallet not connected' }}</span>
        </router-link>

        <q-btn flat dense icon="logout" aria-label="Log out" @click="out">
          <q-tooltip>Log out</q-tooltip>
        </q-btn>
      </q-toolbar>
    </q-header>

    <q-drawer v-model="drawer" show-if-above :width="230" class="bg-navy-900 border-r border-navy-700">
      <q-list padding>
        <q-item
          v-for="[p, i, l] in nav"
          :key="p"
          :to="`/app/${p}`"
          clickable
          v-ripple
          active-class="text-accent-blue bg-navy-800"
        >
          <q-item-section avatar><q-icon :name="i" /></q-item-section>
          <q-item-section>{{ l }}</q-item-section>
        </q-item>
        <q-item v-if="auth.isAdmin" to="/app/admin" clickable v-ripple active-class="text-accent-blue bg-navy-800">
          <q-item-section avatar><q-icon name="admin_panel_settings" /></q-item-section>
          <q-item-section>Admin</q-item-section>
        </q-item>
      </q-list>
    </q-drawer>

    <q-page-container>
      <q-page class="p-4 md:p-8"><router-view /></q-page>
    </q-page-container>
  </q-layout>
</template>