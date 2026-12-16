<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores'
const auth = useAuthStore(), router = useRouter(), drawer = ref(true)
const nav = [['dashboard','space_dashboard','Dashboard'],['vault','inventory_2','Digital vault'],['beneficiaries','group','Beneficiaries'],['check-in','verified','Check-in'],['conditions','tune','Release conditions'],['releases','key','Releases'],['notifications','notifications','Notifications'],['settings','settings','Settings']]
function out() { auth.logout(); router.push('/login') }
</script>
<template><q-layout view="lHh Lpr lFf" class="bg-ink">
  <q-header class="bg-navy-900 border-b border-navy-700"><q-toolbar><q-btn flat dense icon="menu" aria-label="Toggle menu" @click="drawer = !drawer" />
    <q-toolbar-title class="font-extrabold">LegacyLock</q-toolbar-title><span class="text-sm opacity-70 mr-3 hidden sm:inline">{{ auth.user?.email }}</span><q-btn flat dense icon="logout" aria-label="Log out" @click="out" /></q-toolbar></q-header>
  <q-drawer v-model="drawer" show-if-above :width="230" class="bg-navy-900 border-r border-navy-700"><q-list padding>
    <q-item v-for="[p,i,l] in nav" :key="p" :to="`/app/${p}`" clickable v-ripple active-class="text-accent-blue bg-navy-800"><q-item-section avatar><q-icon :name="i" /></q-item-section><q-item-section>{{ l }}</q-item-section></q-item>
    <q-item v-if="auth.isAdmin" to="/app/admin" clickable active-class="text-accent-blue bg-navy-800"><q-item-section avatar><q-icon name="admin_panel_settings" /></q-item-section><q-item-section>Admin</q-item-section></q-item></q-list></q-drawer>
  <q-page-container><q-page class="p-4 md:p-8"><router-view /></q-page></q-page-container></q-layout></template>
