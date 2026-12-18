<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { releaseApi } from '@/services/api'

const loading = ref(true)
const saving = ref(false)
const saved = ref(false)
const error = ref('')

const form = ref({
  inactivityDays: 30,
  graceDays: 7,
  requireVerification: true,
  requiredApprovals: 1,
})

// The server object, kept so fields this page doesn't edit are sent back unchanged
let loaded: Record<string, any> = {}

// Property names your backend might use. The first one found on load is used for saving.
const NAMES: Record<keyof typeof form.value, string[]> = {
  inactivityDays: ['inactivityDays', 'inactivityPeriod', 'inactivityPeriodDays', 'inactivity'],
  graceDays: ['graceDays', 'gracePeriodDays', 'gracePeriod', 'grace'],
  requireVerification: ['requireVerification', 'requireBeneficiaryVerification', 'verificationRequired'],
  requiredApprovals: ['requiredApprovals', 'approvalsRequired', 'approvals'],
}
const keyOf = {} as Record<keyof typeof form.value, string>
for (const f of Object.keys(NAMES) as (keyof typeof form.value)[]) keyOf[f] = NAMES[f][0]

onMounted(async () => {
  try {
    const c: any = (await releaseApi.conditions()) ?? {}
    loaded = c
    for (const f of Object.keys(NAMES) as (keyof typeof form.value)[]) {
      const k = NAMES[f].find((n) => c[n] !== undefined)
      if (k) {
        keyOf[f] = k
        ;(form.value as any)[f] = c[k]
      }
    }
  } catch {
    /* keep defaults, for example for a new account with nothing saved yet */
  } finally {
    loading.value = false
  }
})

const total = computed(() => Number(form.value.inactivityDays) + Number(form.value.graceDays))

async function save() {
  error.value = ''
  saved.value = false
  const f = form.value
  if (!(f.inactivityDays >= 1) || !(f.graceDays >= 0) || !(f.requiredApprovals >= 1)) {
    error.value = 'Inactivity must be at least 1 day, grace cannot be negative, and at least 1 approval is required.'
    return
  }
  saving.value = true
  try {
    const payload: Record<string, any> = { ...loaded }
    for (const k of Object.keys(keyOf) as (keyof typeof form.value)[]) payload[keyOf[k]] = f[k]
    await releaseApi.saveConditions(payload as any)
    loaded = payload
    saved.value = true
  } catch (e: any) {
    error.value = e?.message ?? 'Could not save. Try again.'
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div class="max-w-3xl space-y-5">
    <div>
      <h1 class="text-2xl font-extrabold">Release conditions</h1>
      <p class="text-sm opacity-60">Choose when your assets become eligible for release.</p>
    </div>

    <div v-if="loading" class="text-sm opacity-60">Loading...</div>

    <template v-else>
      <div class="ll-card space-y-4 p-5">
        <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <q-input v-model.number="form.inactivityDays" filled dark type="number" min="1" label="Inactivity period (days)" />
          <q-input v-model.number="form.graceDays" filled dark type="number" min="0" label="Grace period (days)" />
        </div>
        <div>
          <q-toggle v-model="form.requireVerification" label="Require beneficiary verification" />
          <div class="ml-14 text-xs opacity-60">Beneficiaries must confirm their identity before release.</div>
        </div>
        <q-input
          v-model.number="form.requiredApprovals"
          filled dark type="number" min="1"
          label="Required approvals"
          class="sm:w-1/2"
        />
      </div>

      <div class="ll-card p-5">
        <div class="mb-3 font-semibold">What happens, step by step</div>
        <div class="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <div class="rounded-xl border border-white/10 p-3 text-sm">
            <span class="rounded-full bg-emerald-500/15 px-2 py-0.5 text-xs font-semibold text-emerald-400">Day 0</span>
            <div class="mt-2">You check in. Timer restarts.</div>
          </div>
          <div class="rounded-xl border border-white/10 p-3 text-sm">
            <span class="rounded-full bg-blue-500/15 px-2 py-0.5 text-xs font-semibold text-blue-300">Day {{ form.inactivityDays }}</span>
            <div class="mt-2">No check-in. Grace period starts and you get reminders.</div>
          </div>
          <div class="rounded-xl border border-white/10 p-3 text-sm">
            <span class="rounded-full bg-amber-500/15 px-2 py-0.5 text-xs font-semibold text-amber-400">Day {{ total }}</span>
            <div class="mt-2">Assets become eligible for release.</div>
          </div>
        </div>
      </div>

      <div class="flex flex-wrap items-center gap-4">
        <q-btn
          no-caps unelevated label="Save conditions" :loading="saving"
          class="bg-gradient-to-r from-blue-500 to-violet-500 text-white"
          @click="save"
        />
        <span class="text-sm opacity-60">Assets become eligible for release after {{ total }} days without a check-in.</span>
      </div>
      <div v-if="saved" class="text-sm font-semibold text-emerald-400" role="status">Conditions saved.</div>
      <div v-if="error" class="text-sm text-red-400">{{ error }}</div>
    </template>
  </div>
</template>