<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useBeneficiaryStore, useVaultStore } from '@/stores'
import BeneficiaryForm from '@/components/beneficiaries/BeneficiaryForm.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import AsyncState from '@/components/common/AsyncState.vue'
import type { Beneficiary } from '@/types'
const s = useBeneficiaryStore(), v = useVaultStore(), dialog = ref(false), editing = ref<Beneficiary | undefined>(), detail = ref<Beneficiary | null>(null)
onMounted(() => Promise.all([s.fetch(), v.fetch()]).catch(() => {}))
const save = async (b: Partial<Beneficiary>) => { editing.value ? await s.edit(editing.value.id, b) : await s.add(b); dialog.value = false }
const open = (b?: Beneficiary) => { editing.value = b; dialog.value = true }
</script>
<template><div class="space-y-4"><div class="flex items-center"><h1 class="text-2xl font-extrabold flex-1">Beneficiaries</h1><q-btn label="Add beneficiary" no-caps class="ll-grad text-white" @click="open()" /></div>
  <AsyncState :loading="s.loading" :error="s.error" :empty="!s.items.length" empty-text="No beneficiaries yet. Add someone who should receive your assets." @retry="s.fetch()">
    <div class="space-y-3"><div v-for="b in s.items" :key="b.id" class="ll-card p-4 flex items-center gap-3"><div class="flex-1 cursor-pointer" @click="detail = b"><div class="font-semibold">{{ b.fullName }}</div><div class="text-xs opacity-60">{{ b.email }} · {{ b.relationship }}</div></div>
      <StatusBadge :status="b.authStatus" /><q-btn flat dense icon="edit" aria-label="Edit" @click="open(b)" /><q-btn flat dense icon="block" aria-label="Revoke" @click="s.edit(b.id, { authStatus: 'revoked' })" /></div></div></AsyncState>
  <q-dialog v-model="dialog"><div class="ll-card p-5 w-full max-w-md"><BeneficiaryForm :initial="editing" @save="save" /></div></q-dialog>
  <q-dialog :model-value="!!detail" @hide="detail = null"><div v-if="detail" class="ll-card p-5 w-full max-w-md space-y-2"><div class="font-bold text-lg">{{ detail.fullName }}</div><div class="text-sm">Assigned assets</div>
    <div v-for="a in v.items.filter(a => a.beneficiaryIds.includes(detail!.id))" :key="a.id" class="text-sm opacity-80">{{ a.name }}</div></div></q-dialog></div></template>
