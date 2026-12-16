<script setup lang="ts">
import { onMounted } from 'vue'
import { useNotificationStore } from '@/stores'
import AsyncState from '@/components/common/AsyncState.vue'
const s = useNotificationStore(); onMounted(() => s.fetch().catch(() => {}))
const icons = { checkin: 'verified', deadline: 'schedule', verification: 'fact_check', release: 'key' }
</script>
<template><div class="space-y-4"><h1 class="text-2xl font-extrabold">Notifications</h1><AsyncState :loading="s.loading" :error="s.error" :empty="!s.items.length" empty-text="You're all caught up." @retry="s.fetch()">
  <div v-for="n in s.items" :key="n.id" class="ll-card p-4 mb-3 flex gap-3"><q-icon :name="icons[n.type]" class="text-accent-violet" /><div class="flex-1 text-sm">{{ n.message }}</div><div class="text-xs opacity-50">{{ new Date(n.at).toLocaleDateString() }}</div></div></AsyncState></div></template>
