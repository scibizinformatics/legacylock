<script setup lang="ts">
import { toRef } from 'vue'
import { useCountdown } from '@/composables/useCountdown'
const props = defineProps<{ deadline: Date | null }>()
const c = useCountdown(toRef(props, 'deadline'))
</script>
<template><div class="flex gap-3" role="timer" aria-live="off"><div v-for="[l, v] in [['days', c.days], ['hrs', c.hours], ['min', c.minutes], ['sec', c.seconds]]" :key="l" class="ll-card px-3 py-2 text-center min-w-[64px]">
  <div class="text-2xl font-extrabold tabular-nums">{{ String(v).padStart(2, '0') }}</div><div class="text-xs opacity-60">{{ l }}</div></div></div></template>
