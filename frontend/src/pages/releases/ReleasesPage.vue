<script setup lang="ts">
import { onMounted } from 'vue'
import { useReleaseStore } from '@/stores'
import StatusBadge from '@/components/common/StatusBadge.vue'
import AsyncState from '@/components/common/AsyncState.vue'
const s = useReleaseStore(); onMounted(() => s.fetch().catch(() => {}))
</script>
<template><div class="space-y-4"><h1 class="text-2xl font-extrabold">Releases</h1><AsyncState :loading="s.loading" :error="s.error" :empty="!s.items.length" empty-text="No release requests. Your assets stay locked while you check in." @retry="s.fetch()">
  <div v-for="r in s.items" :key="r.id" class="ll-card p-4 mb-3 flex items-center gap-3"><div class="flex-1"><div class="font-semibold">Request {{ r.id }}</div><div class="text-xs opacity-60">{{ new Date(r.createdAt).toLocaleDateString() }}<span v-if="r.txHash"> · tx {{ r.txHash }}</span></div></div><StatusBadge :status="r.status" /></div></AsyncState></div></template>
