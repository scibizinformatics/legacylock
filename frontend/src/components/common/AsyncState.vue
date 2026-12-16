<script setup lang="ts">defineProps<{ loading: boolean; error: string | null; empty?: boolean; emptyText?: string }>(); defineEmits<{ retry: [] }>()</script>
<template><div v-if="loading" class="py-10 text-center"><q-spinner color="primary" size="32px" /></div>
  <div v-else-if="error" class="ll-card p-4 text-red-300">{{ error }} <q-btn flat dense label="Retry" @click="$emit('retry')" /></div>
  <div v-else-if="empty" class="ll-card p-8 text-center opacity-70">{{ emptyText ?? 'Nothing here yet.' }}</div><slot v-else /></template>
