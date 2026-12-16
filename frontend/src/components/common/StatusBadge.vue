<script setup lang="ts">defineProps<{ status: string }>()
const colors: Record<string, string> = { active:'positive', verified:'positive', released:'positive', approved:'positive', invited:'warning', pending:'warning', verifying:'info', archived:'grey', revoked:'negative', rejected:'negative', pending_release:'info' }</script>
<template><q-badge :color="colors[status] ?? 'grey'" :label="status.replace('_', ' ')" /></template>
