<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useVaultStore, useBeneficiaryStore, useCheckinStore, useNotificationStore } from '@/stores'
import { checkinApi } from '@/services/api'
import StatCard from '@/components/dashboard/StatCard.vue'
import CountdownTimer from '@/components/dashboard/CountdownTimer.vue'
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

const lastCheckIn = computed(() => (ci.items.length ? new Date(ci.items[0].at) : null))

// TODO: derive from release conditions
const deadline = computed(() =>
  lastCheckIn.value ? new Date(lastCheckIn.value.getTime() + CHECKIN_DAYS * DAY) : null,
)

const daysLeft = computed(() =>
  deadline.value ? Math.max(0, Math.ceil((deadline.value.getTime() - Date.now()) / DAY)) : null,
)

// how much of the check-in period has passed (0-100)
const progress = computed(() => {
  if (daysLeft.value === null) return 0
  return Math.min(100, Math.max(0, Math.round(((CHECKIN_DAYS - daysLeft.value) / CHECKIN_DAYS) * 100)))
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
    <div class="space-y-6">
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

      <!-- Hero: check-in + setup -->
      <div class="grid grid-cols-1 gap-4 lg:grid-cols-[1.5fr_1fr]">
        <div class="ll-card space-y-4 p-5">
          <div class="font-semibold">Next check-in deadline</div>
          <CountdownTimer :deadline="deadline" />
          <div class="h-2 rounded bg-white/10">
            <div
              class="h-2 rounded bg-gradient-to-r from-blue-500 to-violet-500"
              :style="{ width: progress + '%' }"
            />
          </div>
          <div class="flex flex-wrap items-center gap-4">
            <q-btn
              no-caps
              unelevated
              :label="checkedInToday ? 'Checked in today' : 'Check in now'"
              :loading="checkingIn"
              :disable="checkedInToday"
              :class="checkedInToday ? '' : 'bg-gradient-to-r from-blue-500 to-violet-500 text-white'"
              @click="checkIn"
            />
            <span class="text-sm opacity-60">
              Last check-in: {{ lastCheckIn ? fmt(lastCheckIn) : 'none yet' }} · Every {{ CHECKIN_DAYS }} days
            </span>
          </div>
          <div v-if="checkinError" class="text-sm text-red-400">{{ checkinError }}</div>
        </div>

        <div class="ll-card p-5">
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
      </div>

      <!-- Stats -->
      <div class="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <StatCard label="Digital assets" :value="vault.items.length" icon="inventory_2" />
        <StatCard label="Beneficiaries" :value="ben.items.length" icon="group" />
        <StatCard label="Active conditions" :value="1" icon="tune" />
      </div>

      <!-- Activity + notifications -->
      <div class="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div class="ll-card p-5">
          <div class="mb-2 font-semibold">Recent check-ins</div>
          <div
            v-for="c in recentCheckins"
            :key="c.at"
            class="flex items-center gap-3 border-b border-white/10 py-3 text-sm last:border-0"
          >
            <span class="h-2 w-2 rounded-full bg-blue-500" />
            <span class="flex-1">Checked in successfully</span>
            <span class="opacity-60">{{ fmt(c.at) }}</span>
          </div>
          <div v-if="!recentCheckins.length" class="text-sm opacity-60">No check-ins yet.</div>
        </div>

        <div class="ll-card p-5">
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