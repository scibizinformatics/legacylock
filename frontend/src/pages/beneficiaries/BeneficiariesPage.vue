<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useVaultStore, useBeneficiaryStore } from '@/stores'
import AsyncState from '@/components/common/AsyncState.vue'

const vault = useVaultStore()
const ben = useBeneficiaryStore()

onMounted(() => Promise.all([ben.fetch(), vault.fetch()]).catch(() => {}))

const initials = (name: string) =>
  name.split(' ').filter(Boolean).slice(0, 2).map((w) => w[0].toUpperCase()).join('')

const assetCount = (id: string) => vault.items.filter((a) => a.beneficiaryIds.includes(id)).length

// authStatus: shown as text; green when it looks like a confirmed account.
// If you know the exact values in your AuthStatus type, replace this regex.
const isConfirmed = (status: string) => /^(verified|active|accepted|approved|confirmed)$/i.test(String(status))
const statusLabel = (status: string) => {
  const s = String(status)
  return s.charAt(0).toUpperCase() + s.slice(1).toLowerCase()
}

const relationships = [
  'Spouse', 'Partner', 'Son', 'Daughter', 'Father', 'Mother',
  'Brother', 'Sister', 'Grandchild', 'Friend', 'Lawyer', 'Other',
]

// Add beneficiary dialog
const dialog = ref(false)
const saving = ref(false)
const error = ref('')
const form = ref({ fullName: '', email: '', relationship: '' })

function openDialog() {
  form.value = { fullName: '', email: '', relationship: '' }
  error.value = ''
  dialog.value = true
}

async function save() {
  const f = form.value
  if (!f.fullName.trim() || !/^\S+@\S+\.\S+$/.test(f.email)) {
    error.value = 'Enter a name and a valid email address.'
    return
  }
  if (!f.relationship) {
    error.value = 'Choose a relationship.'
    return
  }
  saving.value = true
  error.value = ''
  try {
    await (ben as any).add({ fullName: f.fullName.trim(), email: f.email.trim(), relationship: f.relationship })
    dialog.value = false
    await ben.fetch()
  } catch (e: any) {
    error.value = e?.message ?? 'Could not save. Try again.'
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <AsyncState :loading="ben.loading" :error="ben.error" @retry="ben.fetch()">
    <div class="space-y-5">
      <!-- Header -->
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 class="text-2xl font-extrabold">Beneficiaries</h1>
          <p class="text-sm opacity-60">People who will receive your assets when a release condition is met</p>
        </div>
        <q-btn
          no-caps unelevated label="Add beneficiary"
          class="bg-gradient-to-r from-blue-500 to-violet-500 text-white"
          @click="openDialog"
        />
      </div>

      <!-- Empty state -->
      <div v-if="!ben.items.length" class="ll-card p-8 text-center text-sm opacity-70">
        No beneficiaries yet. Add someone who should receive your assets.
      </div>

      <!-- Cards -->
      <div v-else class="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <div v-for="b in ben.items" :key="b.id" class="ll-card space-y-4 p-5">
          <div class="flex items-center gap-3">
            <div class="flex h-11 w-11 flex-none items-center justify-center rounded-full bg-blue-500/20 font-extrabold text-blue-300">
              {{ initials(b.fullName) }}
            </div>
            <div class="min-w-0 flex-1">
              <div class="truncate text-base font-bold">{{ b.fullName }}</div>
              <div class="truncate text-sm opacity-60">{{ b.relationship }} · {{ b.email }}</div>
            </div>
            <span
              class="rounded-full px-2.5 py-1 text-xs font-semibold"
              :class="isConfirmed(b.authStatus) ? 'bg-emerald-500/15 text-emerald-400' : 'bg-amber-500/15 text-amber-400'"
            >
              {{ statusLabel(b.authStatus) }}
            </span>
          </div>
          <div>
            <div class="text-2xl font-extrabold">{{ assetCount(b.id) }}</div>
            <div class="text-xs opacity-60">Assets assigned</div>
          </div>
          <div class="flex gap-2">
            <q-btn no-caps outline size="sm" label="Assign assets" to="/app/vault" />
          </div>
        </div>
      </div>

      <div class="ll-card border-dashed p-4 text-center text-sm opacity-60">
        Add someone you trust. They must verify their email before they can receive anything.
      </div>
    </div>

    <!-- Add beneficiary dialog -->
    <q-dialog v-model="dialog">
      <q-card class="ll-card w-[540px] max-w-full space-y-4 p-6" dark>
        <div>
          <div class="text-xl font-extrabold">Add beneficiary</div>
          <div class="text-sm opacity-60">They will get an email to confirm they accept.</div>
        </div>
        <q-input v-model="form.fullName" filled dark label="Full name" />
        <q-input v-model="form.email" filled dark type="email" label="Email address" />
        <q-select
          v-model="form.relationship"
          :options="relationships"
          filled
          dark
          label="Relationship"
          popup-content-class="bg-[#0E1530] text-white"
        />
        <div v-if="error" class="text-sm text-red-400">{{ error }}</div>
        <div class="flex justify-end gap-2">
          <q-btn no-caps flat label="Cancel" v-close-popup />
          <q-btn
            no-caps unelevated label="Send invite" :loading="saving"
            class="bg-gradient-to-r from-blue-500 to-violet-500 text-white"
            @click="save"
          />
        </div>
      </q-card>
    </q-dialog>
  </AsyncState>
</template>