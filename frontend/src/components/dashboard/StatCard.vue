<script setup lang="ts">defineProps<{ label: string; value: string | number; icon: string }>()</script>
<template><div class="ll-card p-4 flex items-center gap-3"><q-icon :name="icon" size="28px" class="text-accent-blue" /><div><div class="text-2xl font-extrabold">{{ value }}</div><div class="text-sm opacity-70">{{ label }}</div></div></div></template>
