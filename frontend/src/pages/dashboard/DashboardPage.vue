<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { useVaultStore, useBeneficiaryStore, useCheckinStore, useNotificationStore } from '@/stores'
import StatCard from '@/components/dashboard/StatCard.vue'
import CountdownTimer from '@/components/dashboard/CountdownTimer.vue'
import AsyncState from '@/components/common/AsyncState.vue'
const vault = useVaultStore(), ben = useBeneficiaryStore(), ci = useCheckinStore(), nt = useNotificationStore()
onMounted(() => Promise.all([vault.fetch(), ben.fetch(), ci.fetch(), nt.fetch()]).catch(() => {}))
const deadline = computed(() => ci.items.length ? new Date(new Date(ci.items[0].at).getTime() + 30 * 864e5) : null) // TODO: derive from release conditions
</script>
<template><AsyncState :loading="vault.loading" :error="vault.error || ben.error" @retry="vault.fetch(); ben.fetch()"><div class="space-y-6">
  <h1 class="text-2xl font-extrabold">Dashboard</h1>
  <div class="grid grid-cols-1 sm:grid-cols-3 gap-4"><StatCard label="Digital assets" :value="vault.items.length" icon="inventory_2" /><StatCard label="Beneficiaries" :value="ben.items.length" icon="group" /><StatCard label="Active conditions" :value="1" icon="tune" /></div>
  <div class="ll-card p-5"><div class="mb-3 font-semibold">Next check-in deadline</div><CountdownTimer :deadline="deadline" /></div>
  <div class="ll-card p-5"><div class="mb-2 font-semibold">Notifications</div><div v-for="n in nt.items" :key="n.id" class="py-1 text-sm">{{ n.message }}</div><div v-if="!nt.items.length" class="opacity-60 text-sm">You're all caught up.</div></div></div></AsyncState></template>
