<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { adminApi } from '@/services/api'
import StatCard from '@/components/dashboard/StatCard.vue'
const stats = ref({ users: 0, assets: 0, releaseRequests: 0 }), error = ref(''); onMounted(() => adminApi.stats().then((s) => (stats.value = s)).catch((e) => (error.value = e.message)))
</script>
<template><div class="space-y-4"><h1 class="text-2xl font-extrabold">Admin</h1><div v-if="error" class="text-red-300">{{ error }}</div>
  <div class="grid sm:grid-cols-3 gap-4"><StatCard label="Users" :value="stats.users" icon="people" /><StatCard label="Registered assets" :value="stats.assets" icon="inventory_2" /><StatCard label="Release requests" :value="stats.releaseRequests" icon="key" /></div>
  <div class="ll-card p-5 text-sm opacity-70">User management, account monitoring and system logs connect to <code>/admin/users</code> and <code>/admin/logs</code> (see README).</div></div></template>
