<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useNotificationStore } from '@/stores'
import AsyncState from '@/components/common/AsyncState.vue'

const nt = useNotificationStore()

onMounted(() => nt.fetch().catch(() => {}))

// Read state is saved in this browser only, until your backend has a `read` field
const KEY = 'legacylock:notif-read'
const readIds = ref<string[]>([])
try {
  const saved = localStorage.getItem(KEY)
  if (saved) readIds.value = JSON.parse(saved)
} catch { /* ignore */ }
watch(
  readIds,
  (v) => {
    try { localStorage.setItem(KEY, JSON.stringify(v)) } catch { /* ignore */ }
  },
  { deep: true },
)

const isRead = (n: any) => n.read === true || readIds.value.includes(String(n.id))

const filter = ref<'all' | 'unread'>('all')

const items = computed<any[]>(() => nt.items as any[])
const unreadCount = computed(() => items.value.filter((n) => !isRead(n)).length)
const visible = computed(() =>
  filter.value === 'unread' ? items.value.filter((n) => !isRead(n)) : items.value,
)

function markRead(n: any) {
  const id = String(n.id)
  if (!readIds.value.includes(id)) readIds.value.push(id)
}

function markAllRead() {
  const ids = new Set(readIds.value)
  items.value.forEach((n) => ids.add(String(n.id)))
  readIds.value = [...ids]
}

// "Just now", "2 days ago", or a short date
function when(n: any) {
  const raw = n.createdAt ?? n.at
  if (!raw) return ''
  const d = new Date(raw)
  const mins = Math.floor((Date.now() - d.getTime()) / 60000)
  if (mins < 1) return 'Just now'
  if (mins < 60) return `${mins} min ago`
  const hrs = Math.floor(mins / 60)
  if (hrs < 24) return `${hrs} hr ago`
  const days = Math.floor(hrs / 24)
  if (days < 7) return `${days} day${days === 1 ? '' : 's'} ago`
  return d.toLocaleDateString(undefined, { month: 'short', day: 'numeric' })
}
</script>

<template>
  <AsyncState :loading="nt.loading" :error="nt.error" @retry="nt.fetch()">
    <div class="max-w-3xl space-y-5">
      <!-- Header -->
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 class="text-2xl font-extrabold">Notifications</h1>
          <p class="text-sm opacity-60">
            {{ unreadCount ? `${unreadCount} unread` : "You're all caught up." }}
          </p>
        </div>
        <q-btn
          v-if="unreadCount"
          no-caps
          outline
          label="Mark all as read"
          @click="markAllRead"
        />
      </div>

      <!-- Filter tabs -->
      <div class="flex gap-2">
        <button
          type="button"
          class="rounded-full border px-4 py-1.5 text-sm font-semibold"
          :class="filter === 'all' ? 'border-transparent bg-[#18264f]' : 'border-white/10 opacity-80'"
          @click="filter = 'all'"
        >
          All
        </button>
        <button
          type="button"
          class="rounded-full border px-4 py-1.5 text-sm font-semibold"
          :class="filter === 'unread' ? 'border-transparent bg-[#18264f]' : 'border-white/10 opacity-80'"
          @click="filter = 'unread'"
        >
          Unread
        </button>
      </div>

      <!-- List -->
      <div class="space-y-3">
        <div
          v-for="n in visible"
          :key="n.id"
          class="ll-card flex cursor-pointer items-start gap-4 p-4"
          :class="isRead(n) ? '' : 'border-blue-700 bg-[#111a3d]'"
          @click="markRead(n)"
        >
          <span
            class="mt-1.5 h-2.5 w-2.5 shrink-0 rounded-full"
            :class="isRead(n) ? 'bg-white/20' : 'bg-blue-500'"
          />
          <div class="min-w-0 flex-1">
            <div v-if="n.title" class="text-sm font-bold">{{ n.title }}</div>
            <div class="text-sm" :class="n.title ? 'mt-1 opacity-70' : 'font-semibold'">
              {{ n.message }}
            </div>
          </div>
          <span class="whitespace-nowrap text-xs opacity-60">{{ when(n) }}</span>
        </div>

        <div v-if="!visible.length" class="ll-card p-5 text-sm opacity-60">
          {{ filter === 'unread' ? 'No unread notifications.' : "You're all caught up." }}
        </div>
      </div>
    </div>
  </AsyncState>
</template>