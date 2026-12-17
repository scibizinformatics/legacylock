<script setup lang="ts">
import { onMounted } from 'vue'
import { useReleaseStore, useVaultStore, useBeneficiaryStore } from '@/stores'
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

// how full each step bar is: done = 100, current = 50, later = 0
function fill(status: string, i: number) {
  const idx = stepIndex(status)
  if (status === 'released') return 100
  return i < idx ? 100 : i === idx ? 50 : 0
}

const badge = (status: string) => {
  if (status === 'released') return { text: 'Released', cls: 'bg-emerald-500/15 text-emerald-400' }
  if (status === 'rejected') return { text: 'Rejected', cls: 'bg-red-500/15 text-red-400' }
  return { text: 'In progress', cls: 'bg-amber-500/15 text-amber-400' }
}
</script>

<template>
  <AsyncState :loading="rel.loading" :error="rel.error" @retry="rel.fetch()">
    <div class="space-y-5">
      <h1 class="text-2xl font-extrabold">Releases</h1>

      <div v-if="!rel.items.length" class="ll-card p-6 text-center text-sm opacity-70">
        No release requests. Your assets stay locked while you check in.
      </div>

      <div v-for="r in rel.items" :key="r.id" class="ll-card space-y-4 p-5">
        <div class="flex items-center gap-3">
          <div class="min-w-0 flex-1">
            <div class="truncate font-bold">Release request from {{ benName(r.beneficiaryId) }}</div>
            <div class="truncate text-sm opacity-60">
              {{ assetName(r.assetId) }} · Requested {{ fmt(r.createdAt) }}
            </div>
          </div>
          <span class="rounded-full px-2.5 py-1 text-xs font-semibold" :class="badge(r.status).cls">
            {{ badge(r.status).text }}
          </span>
        </div>

        <!-- Progress steps (not shown for rejected requests) -->
        <div v-if="r.status !== 'rejected'" class="grid grid-cols-4 gap-2 text-center text-xs sm:text-sm">
          <div v-for="(s, i) in STEPS" :key="s">
            <div class="h-2 rounded bg-white/10">
              <div
                class="h-2 rounded bg-gradient-to-r from-blue-500 to-violet-500"
                :style="{ width: fill(r.status, i) + '%' }"
              />
            </div>
            <div class="mt-1.5" :class="fill(r.status, i) ? '' : 'opacity-60'">{{ s }}</div>
          </div>
        </div>

        <div v-if="r.txHash" class="break-all text-xs opacity-60">Transaction: {{ r.txHash }}</div>

        <div v-if="r.status !== 'released' && r.status !== 'rejected'" class="flex flex-wrap items-center gap-3">
          <q-btn no-caps outline label="Cancel: I'm still here" to="/app/check-in" />
          <span class="text-sm opacity-60">Checking in at any time stops a request.</span>
        </div>
      </div>
    </div>
  </AsyncState>
</template>