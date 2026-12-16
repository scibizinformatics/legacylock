<script setup lang="ts">
import { reactive } from 'vue'
import type { Beneficiary } from '@/types'
const props = defineProps<{ initial?: Partial<Beneficiary> }>(), emit = defineEmits<{ save: [Partial<Beneficiary>] }>()
const f = reactive({ fullName: props.initial?.fullName ?? '', email: props.initial?.email ?? '', relationship: props.initial?.relationship ?? '' })
const emailRule = (v: string) => /^\S+@\S+\.\S+$/.test(v) || 'Enter a valid email address'
</script>
<template><q-form @submit="emit('save', { ...initial, ...f })" class="space-y-3">
  <q-input v-model="f.fullName" label="Full name" filled :rules="[v => !!v || 'Name is required']" />
  <q-input v-model="f.email" label="Email" filled :rules="[emailRule]" /><q-input v-model="f.relationship" label="Relationship" filled />
  <q-btn type="submit" label="Save beneficiary" class="ll-grad text-white w-full" no-caps /></q-form></template>
