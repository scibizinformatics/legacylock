<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { releaseApi } from '@/services/api'

const loading = ref(true)
const saving = ref(false)
const saved = ref(false)
const error = ref('')
const step = ref(1)
const STEPS = ['Timing', 'Verification', 'Review']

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
  requireVerification: ['requireBeneficiaryVerification', 'requireVerification', 'verificationRequired'],
  requiredApprovals: ['requiredApprovals', 'approvalsRequired', 'approvals'],
}
const keyOf = {} as Record<keyof typeof form.value, string>
for (const f of Object.keys(NAMES) as (keyof typeof form.value)[]) keyOf[f] = NAMES[f][0]!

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

// same limits as the server
function problem() {
  const f = form.value
  if (!Number.isInteger(f.inactivityDays) || f.inactivityDays < 7) return 'Inactivity period must be at least 7 days.'
  if (!Number.isInteger(f.graceDays) || f.graceDays < 0) return 'Grace period cannot be negative.'
  if (step.value > 1 && (!Number.isInteger(f.requiredApprovals) || f.requiredApprovals < 1))
    return 'At least 1 approval is required.'
  return ''
}

function next() {
  error.value = problem()
  if (!error.value) step.value++
}
function back() {
  error.value = ''
  saved.value = false
  step.value--
}

async function save() {
  saved.value = false
  error.value = problem()
  if (error.value) return
  saving.value = true
  try {
    const payload: Record<string, any> = { ...loaded }
    for (const k of Object.keys(keyOf) as (keyof typeof form.value)[]) payload[keyOf[k]] = form.value[k]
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
  <div class="mx-auto max-w-3xl space-y-4">
    <div>
      <h1 class="text-2xl font-extrabold">Contract setup</h1>
      <p class="text-sm opacity-60">Choose when your assets become eligible for release.</p>
    </div>

    <div v-if="loading" class="text-sm opacity-60">Loading...</div>

    <template v-else>
      <ol class="flex items-center">
        <li
          v-for="(name, i) in STEPS" :key="name"
          class="flex items-center" :class="i ? 'flex-1' : ''"
          :aria-current="i + 1 === step ? 'step' : undefined"
        >
          <!-- line between steps, fills after clicking Next -->
          <span v-if="i" class="mx-3 h-1 flex-1 rounded" :class="i < step ? 'bg-violet-500' : 'bg-white/10'" />
          <span
            class="flex h-9 w-9 shrink-0 items-center justify-center rounded-full font-bold"
            :class="i < step ? 'bg-violet-500 text-white' : 'bg-white/10'"
          >{{ i + 1 < step ? '✓' : i + 1 }}</span>
          <span class="ml-2 text-sm" :class="i < step ? '' : 'opacity-60'">{{ name }}</span>
        </li>
      </ol>

      <div v-if="step === 1" class="ll-card space-y-3 p-5">
        <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <q-input v-model.number="form.inactivityDays" filled dark type="number" min="7" label="Inactivity period (days)" />
          <q-input v-model.number="form.graceDays" filled dark type="number" min="0" label="Grace period (days)" />
        </div>
        <div class="flex flex-wrap items-center gap-2">
          <span class="text-sm opacity-60">Quick choose:</span>
          <q-btn
            v-for="d in [30, 90, 180, 365]" :key="d"
            no-caps dense outline rounded class="px-3" :label="`${d} days`"
            @click="form.inactivityDays = d"
          />
        </div>
      </div>

      <div v-else-if="step === 2" class="ll-card space-y-4 p-5">
        <div>
          <q-toggle v-model="form.requireVerification" label="Require beneficiary verification" />
          <div class="ml-14 text-xs opacity-60">Beneficiaries must confirm their identity before release.</div>
        </div>
        <q-input
          v-model.number="form.requiredApprovals"
          filled dark type="number" min="1" label="Required approvals" class="sm:w-1/2"
        />
      </div>

      <div v-else class="ll-card space-y-4 p-5">
        <dl class="grid grid-cols-2 gap-y-2 text-sm">
          <dt class="opacity-60">Inactivity period</dt><dd>{{ form.inactivityDays }} days</dd>
          <dt class="opacity-60">Grace period</dt><dd>{{ form.graceDays }} days</dd>
          <dt class="opacity-60">Beneficiary verification</dt><dd>{{ form.requireVerification ? 'Required' : 'Not required' }}</dd>
          <dt class="opacity-60">Approvals needed</dt><dd>{{ form.requiredApprovals }}</dd>
        </dl>
        <div class="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <div
            v-for="[day, text] in [
              ['Day 0', 'You check in. Timer restarts.'],
              [`Day ${form.inactivityDays}`, 'No check-in. Grace period starts.'],
              [`Day ${total}`, 'Assets become eligible for release.'],
            ]"
            :key="text"
            class="rounded-xl border border-white/10 p-3 text-sm"
          >
            <span class="rounded-full bg-blue-500/15 px-2 py-0.5 text-xs font-semibold text-blue-300">{{ day }}</span>
            <div class="mt-2">{{ text }}</div>
          </div>
        </div>
        <div class="rounded-xl border border-amber-800 bg-amber-950 p-3 text-sm text-amber-400">
          Funding the smart contract is planned. Saving here stores your settings only and moves no BCH.
        </div>
      </div>

      <div class="flex items-center gap-3">
        <q-btn v-if="step > 1" no-caps flat label="Back" @click="back" />
        <q-btn
          v-if="step < 3" no-caps unelevated label="Next"
          class="bg-gradient-to-r from-blue-500 to-violet-500 text-white" @click="next"
        />
        <q-btn
          v-else no-caps unelevated label="Save conditions" :loading="saving"
          class="bg-gradient-to-r from-blue-500 to-violet-500 text-white" @click="save"
        />
      </div>
      <div v-if="saved" class="text-sm font-semibold text-emerald-400" role="status">Conditions saved.</div>
      <div v-if="error" class="text-sm text-red-400" role="alert">{{ error }}</div>
    </template>
  </div>
</template>