<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useReleaseStore, useVaultStore, useBeneficiaryStore } from '@/stores'
import { checkinApi } from '@/services/api'
import AsyncState from '@/components/common/AsyncState.vue'

const rel = useReleaseStore()
const vault = useVaultStore()
const ben = useBeneficiaryStore()

onMounted(() => Promise.all([rel.fetch(), vault.fetch(), ben.fetch()]).catch(() => {}))

const fmt = (d: string) =>
  new Date(d).toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' })

const assetName = (id: string) => vault.items.find((a) => a.id === id)?.name ?? 'Unknown asset'
const benName = (id: string) => ben.items.find((b) => b.id === id)?.fullName ?? 'A beneficiary'

const STEPS = ['Requested', 'Verifying', 'Approved', 'Released']
const STATUS_INDEX: Record<string, number> = { pending: 0, verifying: 1, approved: 2, released: 3 }
const stepIndex = (status: string) => STATUS_INDEX[status] ?? 0

const BADGES: Record<string, { text: string; cls: string }> = {
  released: { text: 'Released', cls: 'bg-emerald-500/15 text-emerald-400' },
  rejected: { text: 'Rejected', cls: 'bg-red-500/15 text-red-400' },
  approved: { text: 'Approved', cls: 'bg-blue-500/15 text-blue-300' },
}
const badge = (status: string) =>
  BADGES[status] ?? { text: 'Pending', cls: 'bg-amber-500/15 text-amber-400' }

const items = computed<any[]>(() => rel.items as any[])
const count = (...statuses: string[]) => items.value.filter((r) => statuses.includes(r.status)).length

const summary = computed(() => [
  { label: 'Pending requests', value: count('pending', 'verifying'), cls: 'text-amber-400' },
  { label: 'Approved', value: count('approved'), cls: 'text-blue-300' },
  { label: 'Released', value: count('released'), cls: 'text-emerald-400' },
])

// ---- "I'm still here": check in right here ----
const stopping = ref(false)
const stopError = ref('')
const stopped = ref(false)

async function stillHere() {
  if (stopping.value) return
  stopping.value = true
  stopError.value = ''
  stopped.value = false
  try {
    await checkinApi.confirm()
    await rel.fetch()
    stopped.value = true
  } catch (e: any) {
    stopError.value = e?.message ?? 'Check-in failed. Please try again.'
  } finally {
    stopping.value = false
  }
}
</script>

<template>
  <AsyncState :loading="rel.loading" :error="rel.error" @retry="rel.fetch()">
    <div class="mx-auto max-w-4xl space-y-4">
      <div>
        <h1 class="text-2xl font-extrabold">Releases</h1>
        <p class="text-sm opacity-60">Track requests from beneficiaries to access your assets.</p>
      </div>

      <div class="grid grid-cols-3 gap-3">
        <div v-for="s in summary" :key="s.label" class="ll-card p-4">
          <div class="text-xs opacity-60">{{ s.label }}</div>
          <div class="text-2xl font-extrabold" :class="s.cls">{{ s.value }}</div>
        </div>
      </div>

      <div v-if="stopped" class="rounded-xl border border-emerald-800 bg-emerald-950 px-4 py-3 text-sm" role="status">
        <span class="font-bold text-emerald-400">Check-in confirmed</span>
      </div>
      <div v-if="stopError" class="text-sm text-red-400" role="alert">{{ stopError }}</div>

      <!-- Empty state -->
      <div v-if="!items.length" class="ll-card space-y-2 p-8 text-center">
        <q-icon name="key" size="36px" class="text-accent-violet" />
        <div class="font-bold">No release requests</div>
        <div class="text-sm opacity-60">Requests from your beneficiaries will appear here.</div>
      </div>

      <!-- Requests -->
      <div v-for="r in items" :key="r.id" class="ll-card space-y-4 p-5">
        <div class="flex items-center gap-3">
          <div class="min-w-0 flex-1">
            <div class="truncate font-bold">{{ benName(r.beneficiaryId) }}</div>
            <div class="truncate text-sm opacity-60">
              {{ assetName(r.assetId) }} · Requested {{ fmt(r.createdAt) }}
            </div>
          </div>
          <span class="rounded-full px-2.5 py-1 text-xs font-semibold" :class="badge(r.status).cls">
            {{ badge(r.status).text }}
          </span>
        </div>

        <!-- Connected step flow (hidden for rejected requests) -->
        <ol v-if="r.status !== 'rejected'" class="flex items-center">
          <li
            v-for="(name, i) in STEPS" :key="name"
            class="flex items-center" :class="i ? 'flex-1' : ''"
          >
            <span
              v-if="i" class="mx-2 h-1 flex-1 rounded"
              :class="i <= stepIndex(r.status) ? 'bg-violet-500' : 'bg-white/10'"
            />
            <span
              class="flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-sm font-bold"
              :class="i <= stepIndex(r.status) ? 'bg-violet-500 text-white' : 'bg-white/10'"
            >{{ i < stepIndex(r.status) || r.status === 'released' ? '✓' : i + 1 }}</span>
            <span class="gt-xs ml-2 text-sm" :class="i <= stepIndex(r.status) ? '' : 'opacity-60'">{{ name }}</span>
          </li>
        </ol>

        <div v-if="r.txHash" class="break-all text-xs opacity-60">Transaction: {{ r.txHash }}</div>

        <q-btn
          v-if="r.status !== 'released' && r.status !== 'rejected'"
          no-caps outline label="I’m still here" :loading="stopping" @click="stillHere"
        />
      </div>
    </div>
  </AsyncState>
</template>