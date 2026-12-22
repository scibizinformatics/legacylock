<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useVaultStore, useBeneficiaryStore, useCheckinStore, useNotificationStore } from '@/stores'
import { checkinApi } from '@/services/api'
import StatCard from '@/components/dashboard/StatCard.vue'
import AsyncState from '@/components/common/AsyncState.vue'

const vault = useVaultStore()
const ben = useBeneficiaryStore()
const ci = useCheckinStore()
const nt = useNotificationStore()

onMounted(() =>
  Promise.all([vault.fetch(), ben.fetch(), ci.fetch(), nt.fetch()]).catch(() => {}),
)

const CHECKIN_DAYS = 30
const DAY = 864e5

// ticks every second so the ring stays live
const now = ref(Date.now())
const timer = setInterval(() => (now.value = Date.now()), 1000)
onUnmounted(() => clearInterval(timer))

const lastCheckIn = computed(() => (ci.items.length ? new Date(ci.items[0].at) : null))

// TODO: derive from release conditions
const deadline = computed(() =>
  lastCheckIn.value ? new Date(lastCheckIn.value.getTime() + CHECKIN_DAYS * DAY) : null,
)

const daysLeft = computed(() =>
  deadline.value ? Math.max(0, Math.floor((deadline.value.getTime() - now.value) / DAY)) : null,
)

// how much of the check-in period has passed (0-100)
const progress = computed(() => {
  if (daysLeft.value === null) return 0
  return Math.min(100, Math.max(0, Math.round(((CHECKIN_DAYS - daysLeft.value) / CHECKIN_DAYS) * 100)))
})

const pad = (n: number) => String(n).padStart(2, '0')
const clock = computed(() => {
  if (!deadline.value) return ''
  const sec = Math.floor(Math.max(0, deadline.value.getTime() - now.value) / 1000)
  return `${pad(Math.floor(sec / 3600) % 24)}h ${pad(Math.floor(sec / 60) % 60)}m ${pad(sec % 60)}s`
})
// the ring shows the time that is left
const ring = computed(() => {
  const left = deadline.value ? 100 - progress.value : 0
  return { background: `conic-gradient(#8b5cf6 ${left}%, #27305a 0)` }
})

const status = computed(() => {
  if (!deadline.value) return { label: 'Setup needed', cls: 'border-amber-800 bg-amber-950 text-amber-400' }
  if (daysLeft.value! <= 3) return { label: 'Check-in due soon', cls: 'border-red-800 bg-red-950 text-red-400' }
  return { label: 'Vault protected', cls: 'border-emerald-800 bg-emerald-950 text-emerald-400' }
})

const steps = computed(() => [
  { text: 'Add a digital asset', done: vault.items.length > 0 },
  { text: 'Add a beneficiary', done: ben.items.length > 0 },
  { text: 'Complete your first check-in', done: ci.items.length > 0 },
])
const doneCount = computed(() => steps.value.filter((s) => s.done).length)

const fmt = (d: string | Date) =>
  new Date(d).toLocaleDateString(undefined, { month: 'short', day: 'numeric' })

const recentCheckins = computed(() => ci.items.slice(0, 3))

// ---- check in without leaving the dashboard ----
const checkingIn = ref(false)
const justCheckedIn = ref(false)
const checkinError = ref('')

const checkedInToday = computed(
  () => !!lastCheckIn.value && lastCheckIn.value.toDateString() === new Date().toDateString(),
)

async function checkIn() {
  if (checkingIn.value || checkedInToday.value) return
  checkingIn.value = true
  checkinError.value = ''
  justCheckedIn.value = false
  try {
    await checkinApi.confirm()
    await ci.fetch() // refresh last check-in, countdown and recent list
    justCheckedIn.value = true
  } catch (e: any) {
    checkinError.value = e?.message ?? 'Check-in failed. Please try again.'
  } finally {
    checkingIn.value = false
  }
}
</script>

<template>
  <AsyncState
    :loading="vault.loading"
    :error="vault.error || ben.error"
    @retry="vault.fetch(); ben.fetch()"
  >
    <div class="mx-auto max-w-5xl space-y-3">
      <!-- Header -->
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 class="text-2xl font-extrabold">Dashboard</h1>
          <p class="text-sm opacity-60">
            <template v-if="daysLeft !== null">Your next check-in is due in {{ daysLeft }} days.</template>
            <template v-else>Complete your first check-in to activate your vault.</template>
          </p>
        </div>
        <span class="rounded-full border px-3 py-1.5 text-sm font-semibold" :class="status.cls">
          {{ status.label }}
        </span>
      </div>

      <!-- Success message after checking in -->
      <div
        v-if="justCheckedIn"
        class="flex items-center gap-3 rounded-xl border border-emerald-800 bg-emerald-950 px-4 py-3 text-sm"
        role="status"
      >
        <span class="font-bold text-emerald-400">Check-in confirmed</span>
        <span class="opacity-80">Your next check-in is due in {{ daysLeft }} days.</span>
      </div>

      <!-- Countdown ring + history timeline -->
      <div class="grid grid-cols-1 gap-3 lg:grid-cols-2">
        <div class="ll-card flex flex-col items-center gap-3 p-4 text-center">
          <div class="ring" :style="ring">
            <div class="ring-inner">
              <div class="text-4xl font-extrabold">{{ daysLeft ?? '–' }}</div>
              <div class="text-xs opacity-60">days left</div>
              <div class="text-sm">{{ clock }}</div>
            </div>
          </div>
          <q-btn
            no-caps unelevated rounded
            :label="checkedInToday ? 'Checked in today' : 'Confirm I’m active'"
            :loading="checkingIn"
            :disable="checkedInToday"
            class="bg-gradient-to-r from-blue-500 to-violet-500 px-6 text-white"
            @click="checkIn"
          />
          <div class="text-sm opacity-60">Next deadline: {{ deadline ? fmt(deadline) : 'not set' }} · Every {{ CHECKIN_DAYS }} days</div>
          <div v-if="checkinError" class="text-sm text-red-400">{{ checkinError }}</div>
        </div>

        <div class="ll-card p-4">
          <div class="mb-4 font-semibold">History</div>
          <div v-for="c in recentCheckins" :key="c.at" class="timeline">
            <div class="font-semibold">{{ fmt(c.at) }}</div>
            <div class="text-sm opacity-60">Checked in successfully</div>
          </div>
          <div v-if="!recentCheckins.length" class="text-sm opacity-60">No check-ins yet.</div>
        </div>
      </div>

      <!-- Stats -->
      <div class="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <StatCard label="Digital assets" :value="vault.items.length" icon="inventory_2" />
        <StatCard label="Beneficiaries" :value="ben.items.length" icon="group" />
        <StatCard label="Active conditions" :value="1" icon="tune" />
      </div>

      <div class="grid grid-cols-1 gap-3 lg:grid-cols-2">
        <div class="ll-card p-4">
          <div class="mb-2 flex justify-between">
            <div class="font-semibold">Setup progress</div>
            <div class="text-sm opacity-60">{{ doneCount }} of {{ steps.length }}</div>
          </div>
          <div
            v-for="s in steps"
            :key="s.text"
            class="flex items-center gap-3 border-b border-white/10 py-3 last:border-0"
          >
            <span class="w-10 text-sm font-bold" :class="s.done ? 'text-emerald-400' : 'text-amber-400'">
              {{ s.done ? 'Done' : 'To do' }}
            </span>
            <span class="text-sm">{{ s.text }}</span>
          </div>
        </div>
        <div class="ll-card p-4">
          <div class="mb-2 font-semibold">Notifications</div>
          <div
            v-for="n in nt.items.slice(0, 5)"
            :key="n.id"
            class="border-b border-white/10 py-2 text-sm last:border-0"
          >
            {{ n.message }}
          </div>
          <div v-if="!nt.items.length" class="text-sm opacity-60">You're all caught up.</div>
        </div>
      </div>
    </div>
  </AsyncState>
</template>

<style scoped>
.ring { width: 180px; height: 180px; border-radius: 50%; display: grid; place-items: center; }
.ring-inner { width: 156px; height: 156px; border-radius: 50%; background: #0e1535; display: flex; flex-direction: column; justify-content: center; }
.timeline { position: relative; padding: 0 0 12px 28px; }
.timeline::before { content: ''; position: absolute; left: 0; top: 5px; width: 12px; height: 12px; border-radius: 50%; background: #34d399; }
.timeline:not(:last-child)::after { content: ''; position: absolute; left: 5px; top: 20px; bottom: 0; width: 2px; background: #222d58; }
</style>