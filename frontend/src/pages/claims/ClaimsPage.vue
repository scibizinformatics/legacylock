<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useReleaseStore, useVaultStore, useBeneficiaryStore } from '@/stores'
import AsyncState from '@/components/common/AsyncState.vue'

const rel = useReleaseStore()
const vault = useVaultStore()
const ben = useBeneficiaryStore()

const load = () => Promise.all([rel.fetch(), vault.fetch(), ben.fetch()]).catch(() => {})
onMounted(load)

// same check as the Beneficiaries page
const isConfirmed = (s: string) => /^(verified|active|accepted|approved|confirmed)$/i.test(String(s))

type State = 'locked' | 'review' | 'approved' | 'released' | 'rejected'
const STATES: Record<State, { label: string; cls: string; step: number }> = {
  locked: { label: 'Locked', cls: 'bg-amber-500/15 text-amber-400', step: 0 },
  review: { label: 'In review', cls: 'bg-violet-500/15 text-violet-300', step: 1 },
  approved: { label: 'Approved', cls: 'bg-blue-500/15 text-blue-300', step: 2 },
  released: { label: 'Released', cls: 'bg-emerald-500/15 text-emerald-400', step: 3 },
  rejected: { label: 'Rejected', cls: 'bg-red-500/15 text-red-400', step: 0 },
}
const STEPS = ['Locked', 'In review', 'Approved', 'Released']

function stateOf(confirmed: boolean, request: any): { state: State; note: string } {
  const s = request?.status
  if (s === 'released') return { state: 'released', note: 'This asset has been released.' }
  if (!confirmed) return { state: 'locked', note: 'Invitation not accepted yet.' }
  if (s === 'approved') return { state: 'approved', note: 'Approved, waiting to be released.' }
  if (s === 'pending' || s === 'verifying') return { state: 'review', note: 'The request is being checked.' }
  if (s === 'rejected') return { state: 'rejected', note: 'The last request was rejected.' }
  return { state: 'locked', note: 'No release request yet.' }
}

// One card for each asset + beneficiary pair
const claims = computed(() =>
  vault.items.flatMap((a: any) =>
    (a.beneficiaryIds ?? []).flatMap((id: string) => {
      const b: any = ben.items.find((x: any) => x.id === id)
      if (!b) return []
      // newest request for this pair
      const request: any = (rel.items as any[])
        .filter((r) => r.assetId === a.id && r.beneficiaryId === id)
        .sort((x, y) => String(y.createdAt).localeCompare(String(x.createdAt)))[0]
      return [{
        key: `${a.id}-${id}`,
        asset: a.name,
        category: a.category,
        name: b.fullName,
        txHash: request?.txHash as string | undefined,
        ...stateOf(isConfirmed(b.authStatus), request),
      }]
    }),
  ),
)

const tabs = ['All', 'Locked', 'In review', 'Approved', 'Released', 'Rejected']
const tab = ref('All')
const visible = computed(() =>
  claims.value.filter((c) => tab.value === 'All' || STATES[c.state].label === tab.value),
)
</script>

<template>
  <AsyncState
    :loading="rel.loading || vault.loading || ben.loading"
    :error="rel.error || vault.error || ben.error"
    @retry="load"
  >
    <div class="mx-auto max-w-5xl space-y-5">
      <div>
        <h1 class="text-2xl font-extrabold">Beneficiary claims</h1>
        <p class="text-sm opacity-60">Who is set to receive your assets, and where each one stands</p>
      </div>

      <q-tabs v-model="tab" dense dark align="left" no-caps active-color="blue-4">
        <q-tab v-for="t in tabs" :key="t" :name="t" :label="t" />
      </q-tabs>

      <div v-if="!visible.length" class="ll-card p-8 text-center text-sm opacity-70">
        Nothing to show here yet.
      </div>

      <div class="grid gap-4 md:grid-cols-2">
        <div v-for="c in visible" :key="c.key" class="ll-card space-y-4 p-5">
          <div class="flex items-start justify-between gap-3">
            <div class="min-w-0">
              <div class="truncate text-lg font-bold">{{ c.asset }}</div>
              <div class="text-xs opacity-60">{{ c.category }}</div>
            </div>
            <span class="rounded-full px-2.5 py-1 text-xs font-semibold" :class="STATES[c.state].cls">
              {{ STATES[c.state].label }}
            </span>
          </div>

          <div class="text-sm">For <span class="font-semibold text-emerald-400">{{ c.name }}</span></div>

          <div v-if="c.state !== 'rejected'" class="flex gap-2">
            <div v-for="(s, i) in STEPS" :key="s" class="flex-1 text-center">
              <div class="h-2 rounded" :class="i <= STATES[c.state].step ? 'bg-violet-500' : 'bg-white/10'" />
              <div class="mt-1 text-xs opacity-60">{{ s }}</div>
            </div>
          </div>

          <div class="text-sm opacity-70">{{ c.note }}</div>
          <div v-if="c.txHash" class="break-all text-xs opacity-60">Transaction: {{ c.txHash }}</div>
        </div>
      </div>
    </div>
  </AsyncState>
</template>