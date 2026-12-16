<script setup lang="ts">
import { reactive } from 'vue'
import type { DigitalAsset } from '@/types'
const props = defineProps<{ initial?: Partial<DigitalAsset> }>(), emit = defineEmits<{ save: [Partial<DigitalAsset>, File | null] }>()
const f = reactive({ name: props.initial?.name ?? '', category: props.initial?.category ?? 'Documents', description: props.initial?.description ?? '' }); let file: File | null = null
</script>
<template><q-form @submit="emit('save', { ...initial, ...f }, file)" class="space-y-3">
  <q-input v-model="f.name" label="Asset name" filled :rules="[v => !!v || 'Name is required']" />
  <q-select v-model="f.category" label="Category" filled :options="['Documents','Crypto','Accounts','Media','Other']" />
  <q-input v-model="f.description" label="Description" type="textarea" filled />
  <q-file label="Attach file (encrypted by the backend)" filled @update:model-value="(v: File | null) => (file = v)" />
  <q-btn type="submit" label="Save asset" class="ll-grad text-white w-full" no-caps /></q-form></template>
