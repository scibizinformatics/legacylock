<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { Notify } from 'quasar'
import { useVaultStore } from '@/stores'
import { assetsApi } from '@/services/api'
import AssetForm from '@/components/assets/AssetForm.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import AsyncState from '@/components/common/AsyncState.vue'
import type { DigitalAsset } from '@/types'
const s = useVaultStore(), q = ref(''), cat = ref<string | null>(null), dialog = ref(false), editing = ref<DigitalAsset | undefined>()
onMounted(() => s.fetch().catch(() => {}))
const rows = computed(() => s.items.filter((a) => a.name.toLowerCase().includes(q.value.toLowerCase()) && (!cat.value || a.category === cat.value)))
async function save(a: Partial<DigitalAsset>, file: File | null) {
  try { if (editing.value) await s.edit(editing.value.id, a); else await s.add(a)
    if (file) await assetsApi.upload(editing.value?.id ?? s.items[s.items.length - 1].id, file)
    dialog.value = false; Notify.create({ type: 'positive', message: 'Asset saved' }) } catch (e: any) { Notify.create({ type: 'negative', message: e.message }) }
}
const open = (a?: DigitalAsset) => { editing.value = a; dialog.value = true }
</script>
<template><div class="space-y-4"><div class="flex flex-wrap gap-3 items-center"><h1 class="text-2xl font-extrabold flex-1">Digital vault</h1>
  <q-input v-model="q" dense filled placeholder="Search assets" /><q-select v-model="cat" dense filled clearable :options="['Documents','Crypto','Accounts','Media','Other']" label="Category" style="min-width:150px" />
  <q-btn label="Register asset" no-caps class="ll-grad text-white" @click="open()" /></div>
  <AsyncState :loading="s.loading" :error="s.error" :empty="!rows.length" empty-text="No assets yet. Register your first asset to protect it." @retry="s.fetch()">
    <div class="grid md:grid-cols-2 gap-3"><div v-for="a in rows" :key="a.id" class="ll-card p-4 flex items-center gap-3"><div class="flex-1"><div class="font-semibold">{{ a.name }}</div><div class="text-xs opacity-60">{{ a.category }}</div></div>
      <StatusBadge :status="a.status" /><q-btn flat dense icon="edit" aria-label="Edit" @click="open(a)" /><q-btn flat dense icon="archive" aria-label="Archive" @click="s.edit(a.id, { status: 'archived' })" /><q-btn flat dense icon="delete" aria-label="Delete" @click="s.remove(a.id)" /></div></div></AsyncState>
  <q-dialog v-model="dialog"><div class="ll-card p-5 w-full max-w-md"><AssetForm :initial="editing" @save="save" /></div></q-dialog></div></template>
