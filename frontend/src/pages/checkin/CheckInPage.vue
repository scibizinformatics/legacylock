<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { Notify } from 'quasar'
import { useCheckinStore } from '@/stores'
import { checkinApi } from '@/services/api'
import CountdownTimer from '@/components/dashboard/CountdownTimer.vue'
import AsyncState from '@/components/common/AsyncState.vue'
const s = useCheckinStore(); onMounted(() => s.fetch().catch(() => {}))
const last = computed(() => s.items[0]?.at ? new Date(s.items[0].at) : null), deadline = computed(() => last.value ? new Date(last.value.getTime() + 30 * 864e5) : null)
async function confirm() { try { await checkinApi.confirm(); await s.fetch(); Notify.create({ type: 'positive', message: 'Check-in confirmed' }) } catch (e: any) { Notify.create({ type: 'negative', message: e.message }) } }
</script>
<template><div class="space-y-5"><h1 class="text-2xl font-extrabold">Check-in</h1><AsyncState :loading="s.loading" :error="s.error" @retry="s.fetch()">
  <div class="ll-card p-5 space-y-4"><div class="text-sm opacity-70">Last check-in: {{ last?.toLocaleString() ?? 'never' }}</div><CountdownTimer :deadline="deadline" /><q-btn label="Confirm I'm active" size="lg" no-caps class="ll-grad text-white" @click="confirm" /></div>
  <div class="ll-card p-5"><div class="font-semibold mb-2">History</div><div v-for="c in s.items" :key="c.id" class="text-sm py-1">{{ new Date(c.at).toLocaleString() }} · {{ c.method }}</div></div></AsyncState></div></template>
