<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useCheckinStore } from '@/stores'
import { checkinApi } from '@/services/api'
import CountdownTimer from '@/components/dashboard/CountdownTimer.vue'
import AsyncState from '@/components/common/AsyncState.vue'

const ci = useCheckinStore()
onMounted(() => ci.fetch().catch(() => {}))

// keeps the progress bar and status live
const now = ref(Date.now())
const timer = setInterval(() => (now.value = Date.now()), 1000)
onUnmounted(() => clearInterval(timer))

const CHECKIN_DAYS = 30 // TODO: read from release conditions
const DAY = 864e5
const saving = ref(false)
const error = ref('')
const done = ref(false)

// newest first
const sorted = computed(() =>
  [...ci.items].sort((a, b) => new Date(b.at).getTime() - new Date(a.at).getTime()),
)
const last = computed(() => (sorted.value[0] ? new Date(sorted.value[0].at) : null))
const deadline = computed(() =>
  last.value ? new Date(last.value.getTime() + CHECKIN_DAYS * DAY) : null,
)
const progress = computed(() => {
  if (!deadline.value) return 0
  const left = Math.max(0, deadline.value.getTime() - now.value)
  return Math.min(100, Math.round(((CHECKIN_DAYS * DAY - left) / (CHECKIN_DAYS * DAY)) * 100))
})
const overdue = computed(() => !!deadline.value && now.value > deadline.value.getTime())

const status = computed(() => {
  if (!deadline.value) return { label: 'Not started', cls: 'bg-amber-500/15 text-amber-400' }
  if (overdue.value) return { label: 'Overdue', cls: 'bg-red-500/15 text-red-400' }
  return { label: 'Active', cls: 'bg-emerald-500/15 text-emerald-400' }
})

const stages = [
  ['Active', 'Check in before the deadline.'],
  ['Grace period', 'Planned: extra days to still check in.'],
  ['Verification', 'Planned: beneficiary verifies before release.'],
]

const fmt = (d: string | Date) =>
  new Date(d).toLocaleString(undefined, {
    month: 'short', day: 'numeric', year: 'numeric', hour: 'numeric', minute: '2-digit',
  })

const METHOD: Record<string, string> = { manual: 'Manual', email: 'By email', wallet: 'By wallet' }

async function confirmActive() {
  if (saving.value) return
  error.value = ''
  done.value = false
  saving.value = true
  try {
    await checkinApi.confirm()
    await ci.fetch()
    done.value = true
  } catch (e: any) {
    error.value = e?.message ?? 'Could not check in. Try again.'
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <AsyncState :loading="ci.loading && !ci.items.length" :error="ci.error" @retry="ci.fetch()">
    <div class="space-y-5">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 class="text-2xl font-extrabold">Check-in</h1>
          <p class="text-sm opacity-60">Confirm you’re active to restart your {{ CHECKIN_DAYS }}-day timer.</p>
        </div>
        <span class="rounded-full px-3 py-1.5 text-sm font-semibold" :class="status.cls">
          ● {{ status.label }}
        </span>
      </div>

      <div class="grid grid-cols-1 gap-4 lg:grid-cols-[1.5fr_1fr]">
        <div class="ll-card space-y-4 p-5">
          <div class="font-semibold">Time left to check in</div>
          <CountdownTimer :deadline="deadline" />
          <div class="h-2 rounded bg-white/10">
            <div
              class="h-2 rounded bg-gradient-to-r from-blue-500 to-violet-500"
              :style="{ width: progress + '%' }"
            />
          </div>
          <div class="text-sm opacity-60">
            Next deadline: {{ deadline ? fmt(deadline) : 'check in to start the timer' }}
          </div>
          <q-btn
            no-caps unelevated size="lg" icon="check" label="Confirm I’m active" :loading="saving"
            class="full-width bg-gradient-to-r from-blue-500 to-violet-500 text-white"
            @click="confirmActive"
          />
          <div v-if="done" class="text-sm text-emerald-400" role="status">Check-in confirmed.</div>
          <div v-if="error" class="text-sm text-red-400" role="alert">{{ error }}</div>
        </div>

        <div class="ll-card p-5">
          <div class="mb-1 font-semibold">History</div>
          <div class="max-h-72 overflow-y-auto">
            <div
              v-for="c in sorted" :key="c.id"
              class="flex items-center gap-3 border-b border-white/10 py-3 text-sm last:border-0"
            >
              <q-icon name="check_circle" size="18px" class="text-emerald-400" />
              <div class="flex-1">
                <div>Confirmed active</div>
                <div class="text-xs opacity-60">{{ fmt(c.at) }}</div>
              </div>
              <span class="rounded-full bg-white/10 px-2 py-0.5 text-xs">{{ METHOD[c.method] ?? c.method }}</span>
            </div>
          </div>
          <div v-if="!sorted.length" class="py-3 text-sm opacity-60">No check-ins yet.</div>
        </div>
      </div>

      <div class="ll-card p-5">
        <div class="mb-3 font-semibold">What happens if you miss it</div>
        <div class="grid grid-cols-1 gap-3 md:grid-cols-3">
          <div
            v-for="([title, text], i) in stages" :key="title"
            class="rounded-xl border-2 p-4"
            :class="i === 0 && deadline && !overdue ? 'border-emerald-400' : 'border-white/10'"
          >
            <div class="font-bold">{{ title }}</div>
            <div class="text-sm opacity-60">{{ text }}</div>
          </div>
        </div>
      </div>
    </div>
  </AsyncState>
</template>