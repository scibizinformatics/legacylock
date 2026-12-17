<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useNotificationStore } from '@/stores'
import AsyncState from '@/components/common/AsyncState.vue'

const nt = useNotificationStore()
onMounted(() => nt.fetch().catch(() => {}))

const filter = ref<'all' | 'unread'>('all')
const unread = computed(() => nt.items.filter((n) => !n.read))
const shown = computed(() => (filter.value === 'all' ? nt.items : unread.value))

// a title for each notification type (your data only has a message)
const TITLES: Record<string, string> = {
  deadline: 'Check-in deadline',
  checkin: 'Check-in',
  verification: 'Verification',
  release: 'Release update',
}
const title = (type: string) => TITLES[type] ?? 'Notification'

const fmt = (d: string) =>
  new Date(d).toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' })

const removing = ref<string | null>(null)
async function dismiss(id: string) {
  removing.value = id
  try {
    await nt.remove(id)
  } finally {
    removing.value = null
  }
}
</script>

<template>
  <AsyncState :loading="nt.loading" :error="nt.error" @retry="nt.fetch()">
    <div class="space-y-5">
      <h1 class="text-2xl font-extrabold">Notifications</h1>

      <div class="flex gap-2">
        <button
          type="button"
          class="rounded-full border px-3 py-1 text-xs font-semibold"
          :class="filter === 'all' ? 'border-blue-500 bg-blue-500/20 text-blue-300' : 'border-white/10 opacity-70'"
          @click="filter = 'all'"
        >All {{ nt.items.length }}</button>
        <button
          type="button"
          class="rounded-full border px-3 py-1 text-xs font-semibold"
          :class="filter === 'unread' ? 'border-blue-500 bg-blue-500/20 text-blue-300' : 'border-white/10 opacity-70'"
          @click="filter = 'unread'"
        >Unread {{ unread.length }}</button>
      </div>

      <div class="ll-card px-5 py-1">
        <div
          v-for="n in shown"
          :key="n.id"
          class="flex items-start gap-3 border-b border-white/10 py-3 last:border-0"
        >
          <span
            class="mt-1.5 h-2 w-2 flex-none rounded-full"
            :class="n.read ? 'bg-transparent' : 'bg-blue-400'"
          />
          <div class="min-w-0 flex-1">
            <div class="text-sm font-semibold">{{ title(n.type) }}</div>
            <div class="text-sm opacity-60">{{ n.message }}</div>
          </div>
          <div class="text-xs opacity-60">{{ fmt(n.at) }}</div>
          <q-btn
            flat dense round size="sm" icon="close"
            :loading="removing === n.id"
            aria-label="Dismiss notification"
            @click="dismiss(n.id)"
          />
        </div>
        <div v-if="!shown.length" class="py-4 text-center text-sm opacity-60">You're all caught up.</div>
      </div>
    </div>
  </AsyncState>
</template>