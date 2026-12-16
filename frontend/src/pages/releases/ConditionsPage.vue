<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { Notify } from 'quasar'
import { releaseApi } from '@/services/api'
const c = reactive({ inactivityDays: 30, graceDays: 7, requireBeneficiaryVerification: true, requiredApprovals: 1 }), loading = ref(true)
onMounted(async () => { try { Object.assign(c, await releaseApi.conditions()) } finally { loading.value = false } })
const save = () => releaseApi.saveConditions({ ...c }).then(() => Notify.create({ type: 'positive', message: 'Conditions saved' })).catch((e) => Notify.create({ type: 'negative', message: e.message }))
</script>
<template><q-form @submit="save" class="ll-card p-5 space-y-4 max-w-xl"><h1 class="text-2xl font-extrabold">Release conditions</h1>
  <q-input v-model.number="c.inactivityDays" type="number" label="Inactivity period (days)" filled :rules="[v => v >= 7 || 'Minimum is 7 days']" />
  <q-input v-model.number="c.graceDays" type="number" label="Grace period (days)" filled :rules="[v => v >= 0 || 'Cannot be negative']" />
  <q-toggle v-model="c.requireBeneficiaryVerification" label="Require beneficiary verification" /><q-input v-model.number="c.requiredApprovals" type="number" label="Required approvals" filled :rules="[v => v >= 1 || 'At least 1']" />
  <div class="text-sm opacity-70">Assets become eligible for release after {{ c.inactivityDays + c.graceDays }} days without a check-in.</div>
  <q-btn type="submit" :loading="loading" label="Save conditions" no-caps class="ll-grad text-white" /></q-form></template>
