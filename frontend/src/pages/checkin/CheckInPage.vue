<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useCheckinStore } from '@/stores'
import CountdownTimer from '@/components/dashboard/CountdownTimer.vue'
import AsyncState from '@/components/common/AsyncState.vue'

const ci = useCheckinStore()
onMounted(() => ci.fetch().catch(() => {}))

const CHECKIN_DAYS = 30 // TODO: read from release conditions
const DAY = 864e5
const saving = ref(false)
const error = ref('')

// newest first, so the latest check-in is always items[0]
const sorted = computed(() =>
  [...ci.items].sort((a, b) => new Date(b.at).getTime() - new Date(a.at).getTime()),
)
const last = computed(() => (sorted.value.length ? new Date(sorted.value[0].at) : null))
const deadline = computed(() =>
  last.value ? new Date(last.value.getTime() + CHECKIN_DAYS * DAY) : null,
)
const progress = computed(() => {
  if (!deadline.value) return 0
  const left = Math.max(0, deadline.value.getTime() - Date.now())
  return Math.min(100, Math.round(((CHECKIN_DAYS * DAY - left) / (CHECKIN_DAYS * DAY)) * 100))
})

const fmt = (d: string | Date) =>
  new Date(d).toLocaleString(undefined, {
    month: 'short', day: 'numeric', year: 'numeric', hour: 'numeric', minute: '2-digit',
  })

const METHOD: Record<string, string> = { manual: 'Manual', email: 'By email', wallet: 'By wallet' }

async function confirmActive() {
  error.value = ''
  // Your store's "create a check-in" function. If neither name exists, see the note below.
  const store = ci as any
  const create = store.create ?? store.add
  if (typeof create !== 'function') {
    error.value = 'The check-in store has no create/add function. Check its return list.'
    return
  }
  saving.value = true
  try {
    await create({ method: 'manual' })
    await ci.fetch()
  } catch (e: any) {
    error.value = e?.message ?? 'Could not check in. Try again.'
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <AsyncState :loading="ci.loading" :error="ci.error" @retry="ci.fetch()">
    <div class="space-y-5">
      <h1 class="text-2xl font-extrabold">Check-in</h1>

      <div class="ll-card space-y-4 p-5">
        <div class="flex items-center justify-between">
          <div class="text-sm opacity-60">Last check-in: {{ last ? fmt(last) : 'never' }}</div>
          <span
            v-if="deadline"
            class="rounded-full bg-emerald-500/15 px-2.5 py-1 text-xs font-semibold text-emerald-400"
          >Active</span>
        </div>
        <CountdownTimer :deadline="deadline" />
        <div class="h-2 rounded bg-white/10">
          <div
            class="h-2 rounded bg-gradient-to-r from-blue-500 to-violet-500"
            :style="{ width: progress + '%' }"
          />
        </div>
        <div class="flex flex-wrap items-center gap-4">
          <q-btn
            no-caps unelevated size="lg" label="Confirm I'm active" :loading="saving"
            class="bg-gradient-to-r from-blue-500 to-violet-500 text-white"
            @click="confirmActive"
          />
          <span class="text-sm opacity-60">Checking in restarts your {{ CHECKIN_DAYS }}-day timer.</span>
        </div>
        <div v-if="error" class="text-sm text-red-400">{{ error }}</div>
      </div>

      <div class="ll-card p-5">
        <div class="mb-1 font-semibold">History</div>
        <div
          v-for="c in sorted" :key="c.id"
          class="flex items-center gap-3 border-b border-white/10 py-3 text-sm last:border-0"
        >
          <span class="flex-1">Confirmed active</span>
          <span class="rounded-full bg-white/10 px-2 py-0.5 text-xs">{{ METHOD[c.method] ?? c.method }}</span>
          <span class="opacity-60">{{ fmt(c.at) }}</span>
        </div>
        <div v-if="!ci.items.length" class="py-3 text-sm opacity-60">No check-ins yet.</div>
      </div>
    </div>
  </AsyncState>
</template>