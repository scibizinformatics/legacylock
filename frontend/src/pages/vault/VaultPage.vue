<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useVaultStore, useBeneficiaryStore } from '@/stores'
import { assetsApi } from '@/services/api'
import AsyncState from '@/components/common/AsyncState.vue'

const vault = useVaultStore()
const ben = useBeneficiaryStore()

onMounted(() => Promise.all([vault.fetch(), ben.fetch()]).catch(() => {}))

const search = ref('')
const category = ref('All')
const categoryOptions = ['Document', 'Crypto key', 'Account']

// chips: All + every category that exists in your data
const chips = computed(() => {
  const fromData = vault.items.map((a) => a.category).filter(Boolean)
  return ['All', ...Array.from(new Set([...categoryOptions, ...fromData]))]
})

const filtered = computed(() =>
  vault.items.filter(
    (a) =>
      (category.value === 'All' || a.category === category.value) &&
      a.name.toLowerCase().includes(search.value.toLowerCase()),
  ),
)

const countBy = (c: string) =>
  c === 'All' ? vault.items.length : vault.items.filter((a) => a.category === c).length

const assignedCount = computed(() => vault.items.filter((a) => a.beneficiaryIds.length > 0).length)

// an asset can have several beneficiaries
const benNames = (ids: string[]) =>
  ids
    .map((id) => ben.items.find((b) => b.id === id)?.fullName)
    .filter(Boolean)
    .join(', ')

// Register asset dialog
const dialog = ref(false)
const saving = ref(false)
const error = ref('')
const form = ref({ name: '', category: 'Document', notes: '', file: null as File | null })

function openDialog() {
  form.value = { name: '', category: 'Document', notes: '', file: null }
  error.value = ''
  dialog.value = true
}

async function save() {
  if (!form.value.name.trim()) {
    error.value = 'Enter an asset name.'
    return
  }
  saving.value = true
  error.value = ''
  try {
    // adjust to your store's add method and payload if it complains
    await (vault as any).add({
      name: form.value.name,
      category: form.value.category,
      description: form.value.notes,
      file: form.value.file,
    })
    dialog.value = false
    await vault.fetch()
  } catch (e: any) {
    error.value = e?.message ?? 'Could not save. Try again.'
  } finally {
    saving.value = false
  }
}

// Assign heir dialog
const assignDialog = ref(false)
const assigning = ref(false)
const assignError = ref('')
const assignAsset = ref<any>(null)
const selectedIds = ref<string[]>([])

const benOptions = computed(() =>
  ben.items.map((b: any) => ({ label: b.fullName, value: b.id })),
)

function openAssign(a: any) {
  assignAsset.value = a
  selectedIds.value = [...(a.beneficiaryIds ?? [])]
  assignError.value = ''
  assignDialog.value = true
}

async function saveAssign() {
  if (!assignAsset.value) return
  if (!selectedIds.value.length) {
    assignError.value = 'Choose at least one beneficiary.'
    return
  }
  assigning.value = true
  assignError.value = ''
  try {
    await assetsApi.update(assignAsset.value.id, { beneficiaryIds: selectedIds.value })
    assignDialog.value = false
    await vault.fetch()
  } catch (e: any) {
    assignError.value = e?.message ?? 'Could not save. Try again.'
  } finally {
    assigning.value = false
  }
}
</script>

<template>
  <AsyncState :loading="vault.loading" :error="vault.error" @retry="vault.fetch()">
    <div class="space-y-5">
      <!-- Header -->
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 class="text-2xl font-extrabold">Digital vault</h1>
          <p class="text-sm opacity-60">
            {{ vault.items.length }} assets protected · {{ assignedCount }} assigned to beneficiaries
          </p>
        </div>
        <div class="flex flex-wrap items-center gap-3">
          <q-input v-model="search" dense filled dark placeholder="Search assets" style="width: 220px" />
          <q-btn
            no-caps unelevated label="Register asset"
            class="bg-gradient-to-r from-blue-500 to-violet-500 text-white"
            @click="openDialog"
          />
        </div>
      </div>

      <!-- Category chips -->
      <div class="flex flex-wrap gap-2">
        <button
          v-for="c in chips" :key="c" type="button"
          class="rounded-full border px-3 py-1 text-xs font-semibold"
          :class="category === c ? 'border-blue-500 bg-blue-500/20 text-blue-300' : 'border-white/10 opacity-70'"
          @click="category = c"
        >
          {{ c }} {{ countBy(c) }}
        </button>
      </div>

      <!-- Empty state -->
      <div v-if="!vault.items.length" class="ll-card p-8 text-center text-sm opacity-70">
        No assets yet. Register your first asset to protect it.
      </div>

      <!-- Table -->
      <div v-else class="ll-card overflow-x-auto p-0">
        <div class="grid min-w-[720px] grid-cols-[2.2fr_1fr_1.2fr_1fr_1fr] gap-3 border-b border-white/10 px-5 py-3 text-xs font-semibold opacity-60">
          <div>Asset</div><div>Category</div><div>Beneficiary</div><div>Status</div><div>Action</div>
        </div>
        <div
          v-for="a in filtered" :key="a.id"
          class="grid min-w-[720px] grid-cols-[2.2fr_1fr_1.2fr_1fr_1fr] items-center gap-3 border-b border-white/10 px-5 py-4 text-sm last:border-0"
        >
          <div class="min-w-0">
            <div class="truncate font-semibold">{{ a.name }}</div>
            <div v-if="a.fileName || a.description" class="truncate text-xs opacity-60">
              {{ a.fileName || a.description }}
            </div>
          </div>
          <div>{{ a.category }}</div>
          <div :class="a.beneficiaryIds.length ? 'font-semibold text-emerald-400' : 'text-amber-400'">
            {{ a.beneficiaryIds.length ? benNames(a.beneficiaryIds) : 'Not assigned' }}
          </div>
          <div>
            <span
              class="rounded-full px-2.5 py-1 text-xs font-semibold"
              :class="a.beneficiaryIds.length ? 'bg-emerald-500/15 text-emerald-400' : 'bg-amber-500/15 text-amber-400'"
            >
              {{ a.beneficiaryIds.length ? 'Protected' : 'Needs heir' }}
            </span>
          </div>
          <div>
            <q-btn
              v-if="!a.beneficiaryIds.length"
              no-caps outline dense size="sm" label="Assign heir" class="px-3"
              @click="openAssign(a)"
            />
            <q-btn
              v-else
              no-caps flat dense size="sm" label="Edit" class="text-blue-300"
              @click="openAssign(a)"
            />
          </div>
        </div>
        <div v-if="!filtered.length" class="p-6 text-center text-sm opacity-60">No assets match your search.</div>
      </div>

      <p class="text-xs opacity-60">
        Tip: every asset needs a beneficiary and a release condition before it can be released.
      </p>
    </div>

    <!-- Register asset dialog -->
    <q-dialog v-model="dialog">
      <q-card class="ll-card w-[540px] max-w-full space-y-4 p-6" dark>
        <div>
          <div class="text-xl font-extrabold">Register asset</div>
          <div class="text-sm opacity-60">Asset details</div>
        </div>
        <q-input v-model="form.name" filled dark label="Asset name" />
        <q-select
          v-model="form.category" filled dark label="Category" :options="categoryOptions"
          popup-content-class="bg-[#0E1530] text-white"
        />
        <q-file v-model="form.file" filled dark label="Upload file (PDF, JPG, PNG, TXT)" />
        <q-input v-model="form.notes" filled dark type="textarea" autogrow label="Notes for your beneficiary (optional)" />
        <div class="text-sm text-emerald-400">Only you and your beneficiary can open this file.</div>
        <div v-if="error" class="text-sm text-red-400">{{ error }}</div>
        <div class="flex justify-end gap-2">
          <q-btn no-caps flat label="Cancel" v-close-popup />
          <q-btn
            no-caps unelevated label="Save asset" :loading="saving"
            class="bg-gradient-to-r from-blue-500 to-violet-500 text-white"
            @click="save"
          />
        </div>
      </q-card>
    </q-dialog>

    <!-- Assign heir dialog -->
    <q-dialog v-model="assignDialog">
      <q-card class="ll-card w-[480px] max-w-full space-y-4 p-6" dark>
        <div>
          <div class="text-xl font-extrabold">Assign heir</div>
          <div class="text-sm opacity-60">{{ assignAsset?.name }}</div>
        </div>

        <template v-if="benOptions.length">
          <q-select
            v-model="selectedIds"
            filled dark multiple use-chips emit-value map-options
            label="Beneficiaries"
            :options="benOptions"
            popup-content-class="bg-[#0E1530] text-white"
          />
        </template>
        <div v-else class="text-sm opacity-70">
          You have no beneficiaries yet.
          <router-link to="/app/beneficiaries" class="text-blue-300 underline" @click="assignDialog = false">
            Add a beneficiary
          </router-link>
          first.
        </div>

        <div v-if="assignError" class="text-sm text-red-400">{{ assignError }}</div>
        <div class="flex justify-end gap-2">
          <q-btn no-caps flat label="Cancel" v-close-popup />
          <q-btn
            v-if="benOptions.length"
            no-caps unelevated label="Save" :loading="assigning"
            class="bg-gradient-to-r from-blue-500 to-violet-500 text-white"
            @click="saveAssign"
          />
        </div>
      </q-card>
    </q-dialog>
  </AsyncState>
</template>